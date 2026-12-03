"""In-memory private-chat navigation for an injected offline transport."""

from asyncio import Lock, Task, create_task, wait
from dataclasses import dataclass, field, replace
from math import isfinite
from typing import Protocol

from aiogram.methods import AnswerCallbackQuery
from aiogram.types import CallbackQuery, Message

from parallel_bot.copy import COPY, DEFAULT_LANGUAGE
from parallel_bot.delivery import (
    DEFAULT_TRANSPORT_TIMEOUT,
    MessageTransport,
    NavigationDelivery,
    SendReconciler,
    await_transport,
)
from parallel_bot.fixtures import FixtureSource, Quote, QuoteSource, valid_quote
from parallel_bot.onboarding import (
    ChannelOnboarding,
    Membership,
    MembershipFixtures,
    MembershipSource,
)
from parallel_bot.screens import Frame, Screen, View, render

DEFAULT_MAX_SESSIONS = 1024


class NavigationTransport(MessageTransport, Protocol):
    async def answer(self, request: AnswerCallbackQuery, /) -> None: ...


@dataclass(slots=True)
class Session:
    lock: Lock = field(default_factory=Lock)
    language: str = DEFAULT_LANGUAGE
    delivery: NavigationDelivery | None = None
    message_id: int | None = None
    frame: Frame | None = None
    admitted: bool = False
    read: Task[Quote | Membership] | None = None


def _owns_chat(message: Message, user_id: int) -> bool:
    return message.chat.type == "private" and message.chat.id == user_id and user_id > 0


def _consume_read(task: Task[Quote | Membership]) -> None:
    if not task.cancelled():
        task.exception()


class BotNavigation:
    """Keep admitted private chats for the lifetime of one offline event loop."""

    def __init__(
        self,
        transport: NavigationTransport,
        source: QuoteSource | None = None,
        *,
        onboarding: ChannelOnboarding | None = None,
        membership_source: MembershipSource | None = None,
        read_timeout: float = 2.0,
        reconcile_send: SendReconciler | None = None,
        transport_timeout: float = DEFAULT_TRANSPORT_TIMEOUT,
        max_sessions: int = DEFAULT_MAX_SESSIONS,
    ) -> None:
        if not isfinite(read_timeout) or read_timeout <= 0:
            raise ValueError("Fixture read timeout must be finite and positive")
        if not isfinite(transport_timeout) or transport_timeout <= 0:
            raise ValueError("Transport timeout must be finite and positive")
        if type(max_sessions) is not int or max_sessions <= 0:
            raise ValueError("Session capacity must be a positive integer")
        self._transport = transport
        self._source = source if source is not None else FixtureSource()
        self._onboarding = onboarding if onboarding is not None else ChannelOnboarding()
        self._membership = (
            membership_source if membership_source is not None else MembershipFixtures()
        )
        self._read_timeout = read_timeout
        self._reconcile_send = reconcile_send
        self._transport_timeout = transport_timeout
        self._max_sessions = max_sessions
        self._sessions: dict[int, Session] = {}

    async def start(self, message: Message) -> None:
        user = message.from_user
        if user is None or user.is_bot or not _owns_chat(message, user.id):
            return
        chat_id = message.chat.id
        session = self._sessions.get(chat_id)
        if session is None:
            # Check and reserve before awaiting within this event loop.
            if len(self._sessions) >= self._max_sessions:
                return
            session = Session()
            self._sessions[chat_id] = session
        async with session.lock:
            gated = (
                self._onboarding.enabled
                and not session.admitted
                and chat_id not in self._onboarding.existing_customers
            )
            view = View(Screen.MEMBERSHIP if gated else Screen.HOME)
            frame = self._render(view, session.language)
            if session.delivery is None:
                session.delivery = NavigationDelivery(
                    self._transport,
                    chat_id=chat_id,
                    reconcile_send=self._reconcile_send,
                    transport_timeout=self._transport_timeout,
                )
            if not await self._show(session, frame):
                return
        if gated:
            await self._resolve(session, view, frame, chat_id)

    async def callback(self, query: CallbackQuery) -> None:
        message = query.message
        user = query.from_user
        session = self._sessions.get(user.id)
        if (
            user.is_bot
            or not isinstance(message, Message)
            or not _owns_chat(message, user.id)
            or session is None
        ):
            await self._answer(query, COPY[DEFAULT_LANGUAGE]["stale"])
            return

        async with session.lock:
            frame = session.frame
            view = (
                frame.choices.get(query.data or "")
                if frame is not None and message.message_id == session.message_id
                else None
            )
            if view is None:
                await self._answer(query, COPY[session.language]["stale"])
                return
            await self._answer(query)
            language = view.language_override or session.language
            next_frame = self._render(view, language)
            if not await self._show(session, next_frame):
                return
            session.language = language
        if view.screen == Screen.SUMMARY or (
            view.screen == Screen.MEMBERSHIP and view.membership is None
        ):
            await self._resolve(session, view, next_frame, user.id)

    async def _answer(self, query: CallbackQuery, text: str | None = None) -> None:
        request = AnswerCallbackQuery(callback_query_id=query.id, text=text)
        try:
            await await_transport(
                create_task(self._transport.answer(request)), self._transport_timeout
            )
        except Exception:
            # The acknowledgement does not determine whether navigation is authorized.
            return

    def _render(self, view: View, language: str) -> Frame:
        return render(view, language, channel_url=self._onboarding.channel_url)

    async def _show(self, session: Session, frame: Frame) -> bool:
        assert session.delivery is not None
        try:
            result = await session.delivery.deliver(frame.text, reply_markup=frame.keyboard)
        except Exception:
            # Transport errors can contain request details. No retry or fallback is issued here.
            return False
        finally:
            if session.delivery.frame_uncertain:
                self._clear_frame(session)
        session.message_id = result.message_id
        self._clear_frame(session)
        session.frame = frame
        return True

    @staticmethod
    def _clear_frame(session: Session) -> None:
        session.frame = None
        if session.read is not None:
            session.read.cancel()
            session.read = None

    async def _read_fixture(self, view: View, user_id: int) -> Quote | Membership:
        if view.screen == Screen.MEMBERSHIP:
            return await self._membership.read_membership(user_id)
        return await self._source.read_quote(view.selection)

    async def _bounded_result(self, task: Task[Quote | Membership]) -> Quote | Membership | None:
        try:
            done, _ = await wait((task,), timeout=self._read_timeout)
            return task.result() if done and not task.cancelled() else None
        except Exception:
            return None
        finally:
            if not task.done() and not task.cancelling():
                task.cancel()

    async def _resolve(self, session: Session, view: View, pending: Frame, user_id: int) -> None:
        async with session.lock:
            if session.frame is not pending:
                return
            task = session.read = create_task(self._read_fixture(view, user_id))
            task.add_done_callback(_consume_read)

        result = await self._bounded_result(task)
        async with session.lock:
            if session.frame is not pending:
                return
            session.read = None
            if view.screen == Screen.MEMBERSHIP:
                state = result if isinstance(result, Membership) else Membership.UNAVAILABLE
                final = View() if state is Membership.MEMBER else replace(view, membership=state)
            else:
                final = (
                    replace(view, quote=result)
                    if isinstance(result, Quote) and valid_quote(result, view.selection)
                    else replace(view, failed=True)
                )
            shown = await self._show(session, self._render(final, session.language))
            if shown and view.screen == Screen.MEMBERSHIP and final.screen == Screen.HOME:
                session.admitted = True
