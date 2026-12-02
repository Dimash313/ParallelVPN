"""In-memory private-chat navigation for an injected offline transport."""

from asyncio import Lock
from dataclasses import dataclass, field, replace
from typing import Protocol

from aiogram.methods import AnswerCallbackQuery, SendMessage
from aiogram.types import CallbackQuery, Message

from parallel_bot.copy import COPY, DEFAULT_LANGUAGE
from parallel_bot.delivery import (
    DeliveryUnconfirmed,
    MessageTransport,
    NavigationDelivery,
    ReplacementUnresolved,
)
from parallel_bot.fixtures import FixtureSource, QuoteSource, QuoteUnavailable
from parallel_bot.screens import Frame, Screen, View, render


class NavigationTransport(MessageTransport, Protocol):
    async def answer(self, request: AnswerCallbackQuery, /) -> None: ...


@dataclass(slots=True)
class Session:
    lock: Lock = field(default_factory=Lock)
    language: str = DEFAULT_LANGUAGE
    delivery: NavigationDelivery | None = None
    message_id: int | None = None
    frame: Frame | None = None
    started: bool = False


def _owns_chat(message: Message, user_id: int) -> bool:
    return message.chat.type == "private" and message.chat.id == user_id and user_id > 0


class BotNavigation:
    def __init__(self, transport: NavigationTransport, source: QuoteSource | None = None) -> None:
        self._transport = transport
        self._source = source if source is not None else FixtureSource()
        self._sessions: dict[int, Session] = {}

    async def start(self, message: Message) -> None:
        user = message.from_user
        if user is None or user.is_bot or not _owns_chat(message, user.id):
            return
        chat_id = message.chat.id
        session = self._sessions.setdefault(chat_id, Session())
        async with session.lock:
            frame = render(View(), session.language)
            if session.delivery is None:
                if session.started:
                    raise ReplacementUnresolved("Confirm the initial navigation message first")
                # A cancelled or ambiguous send must not start a duplicate menu.
                session.started = True
                sent = await self._transport.send(
                    SendMessage(
                        chat_id=chat_id,
                        text=frame.text,
                        reply_markup=frame.keyboard,
                        parse_mode=None,
                    )
                )
                if (
                    not isinstance(sent, Message)
                    or not _owns_chat(sent, chat_id)
                    or sent.message_id <= 0
                ):
                    raise DeliveryUnconfirmed("Send response did not confirm the private menu")
                session.delivery = NavigationDelivery(
                    self._transport,
                    chat_id=chat_id,
                    message_id=sent.message_id,
                )
                session.message_id = sent.message_id
                session.frame = frame
            else:
                await self._show(session, frame)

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
            next_frame = render(view, language)
            await self._show(session, next_frame)
            session.language = language
        if view.screen == Screen.SUMMARY:
            await self._resolve_quote(session, view, next_frame)

    async def _answer(self, query: CallbackQuery, text: str | None = None) -> None:
        await self._transport.answer(AnswerCallbackQuery(callback_query_id=query.id, text=text))

    async def _show(self, session: Session, frame: Frame) -> None:
        assert session.delivery is not None
        result = await session.delivery.deliver(frame.text, reply_markup=frame.keyboard)
        session.message_id = result.message_id
        session.frame = frame

    async def _resolve_quote(self, session: Session, view: View, pending: Frame) -> None:
        try:
            quote = await self._source.read_quote(view.selection)
        except QuoteUnavailable:
            quote = None
        async with session.lock:
            if session.frame is not pending:
                return
            final = (
                replace(view, quote=quote)
                if quote is not None and quote.selection == view.selection
                else replace(view, failed=True)
            )
            await self._show(session, render(final, session.language))
