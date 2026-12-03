"""In-memory private-chat navigation for an injected offline transport."""

from asyncio import Lock, Task, create_task, wait
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field, replace
from functools import partial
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
DEFAULT_MAX_ACK_TASKS = 32
DEFAULT_MAX_READ_TASKS = 16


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


class _TaskCapacity[T]:
    """Own unfinished tasks on one event loop, even after their waiters leave."""

    def __init__(self, capacity: int, setting: str) -> None:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError(f"{setting} must be a positive integer")
        self._capacity = capacity
        self._tasks: dict[object, Task[T] | None] = {}

    def start(self, operation: Callable[[], Coroutine[object, object, T]]) -> Task[T] | None:
        if len(self._tasks) >= self._capacity:
            return None
        coroutine = operation()
        slot = object()
        self._tasks[slot] = None
        try:
            task = create_task(coroutine)
        except BaseException:
            coroutine.close()
            del self._tasks[slot]
            raise
        self._tasks[slot] = task
        task.add_done_callback(partial(self._finish, slot))
        return task

    def _finish(self, slot: object, task: Task[T]) -> None:
        del self._tasks[slot]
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
        max_ack_tasks: int = DEFAULT_MAX_ACK_TASKS,
        max_read_tasks: int = DEFAULT_MAX_READ_TASKS,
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
        self._acks = _TaskCapacity[None](max_ack_tasks, "max_ack_tasks")
        self._reads = _TaskCapacity[Quote | Membership](max_read_tasks, "max_read_tasks")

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
            task = self._acks.start(lambda: self._transport.answer(request))
            if task is not None:
                await await_transport(task, self._transport_timeout)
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
        read = session.read
        session.read = None
        if read is not None and not read.done() and not read.cancelling():
            read.cancel()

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
            task = session.read = self._reads.start(lambda: self._read_fixture(view, user_id))

        result = await self._bounded_result(task) if task is not None else None
        async with session.lock:
            if session.frame is not pending or session.read is not task:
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
