"""Edit-first delivery through an injected Telegram transport."""

from asyncio import Lock
from dataclasses import dataclass
from enum import StrEnum
from time import monotonic_ns
from typing import Protocol, TypeGuard

from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.methods import EditMessageText, SendMessage
from aiogram.types import InlineKeyboardMarkup, Message

_NOT_MODIFIED = frozenset(
    {
        "Bad Request: message is not modified",
        "Bad Request: message is not modified: specified new message content and reply markup "
        "are exactly the same as a current content and reply markup of the message",
    }
)
_EDIT_UNAVAILABLE = frozenset(
    {"Bad Request: message to edit not found", "Bad Request: message can't be edited"}
)
_NS_PER_SECOND = 1_000_000_000


class MessageTransport(Protocol):
    """Execute each supplied method once and propagate its original aiogram errors."""

    async def edit(self, request: EditMessageText, /) -> Message | bool: ...

    async def send(self, request: SendMessage, /) -> Message: ...


class DeliveryStatus(StrEnum):
    EDITED = "edited"
    UNCHANGED = "unchanged"
    REPLACED = "replaced"


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    status: DeliveryStatus
    message_id: int


class DeliveryRateLimited(Exception):
    """The caller may try again after the indicated whole seconds."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("Telegram delivery is rate limited")
        self.retry_after = retry_after


class DeliveryUnconfirmed(Exception):
    """The transport did not confirm the expected chat message."""


class ReplacementUnresolved(Exception):
    """The caller must confirm the current message before continuing delivery."""


class NavigationDelivery:
    """One event-loop instance for an existing navigation message in a regular chat.

    Reuse the instance for updates. A confirmed replacement becomes the next edit target.
    An unconfirmed replacement blocks subsequent calls until the caller reconciles the
    message externally and creates a new instance with its confirmed ID.
    """

    def __init__(self, transport: MessageTransport, *, chat_id: int, message_id: int) -> None:
        if type(chat_id) is not int or chat_id == 0:
            raise ValueError("A nonzero numeric chat ID is required")
        if type(message_id) is not int or message_id <= 0:
            raise ValueError("A positive existing message ID is required")
        self._transport = transport
        self._chat_id = chat_id
        self._message_id = message_id
        self._lock = Lock()
        self._retry_at = 0
        self._replacement_unresolved = False

    async def deliver(
        self, text: str, *, reply_markup: InlineKeyboardMarkup | None = None
    ) -> DeliveryResult:
        """Make one edit attempt and, for an allowlisted rejection, one send attempt."""
        if not text.strip():
            raise ValueError("Navigation message text is required")

        async with self._lock:
            if self._replacement_unresolved:
                raise ReplacementUnresolved("Confirm the replacement before delivering again")
            remaining = self._retry_at - monotonic_ns()
            if remaining > 0:
                raise DeliveryRateLimited((remaining + _NS_PER_SECOND - 1) // _NS_PER_SECOND)

            request = EditMessageText(
                chat_id=self._chat_id,
                message_id=self._message_id,
                text=text,
                parse_mode=None,
                reply_markup=reply_markup,
            )
            try:
                edited = await self._transport.edit(request)
            except TelegramRetryAfter as error:
                limit = self._rate_limit(error, request)
                if limit is None:
                    raise
                raise limit from None
            except TelegramBadRequest as error:
                if error.method is not request or not isinstance(error.message, str):
                    raise
                if error.message in _NOT_MODIFIED:
                    return DeliveryResult(DeliveryStatus.UNCHANGED, self._message_id)
                if error.message not in _EDIT_UNAVAILABLE:
                    raise
            else:
                if not self._same_chat(edited) or edited.message_id != self._message_id:
                    raise DeliveryUnconfirmed("Edit response did not confirm the target message")
                return DeliveryResult(DeliveryStatus.EDITED, self._message_id)

            return await self._replace(text, reply_markup)

    async def _replace(
        self, text: str, reply_markup: InlineKeyboardMarkup | None
    ) -> DeliveryResult:
        request = SendMessage(
            chat_id=self._chat_id, text=text, parse_mode=None, reply_markup=reply_markup
        )
        # Set this before awaiting, so cancellation also leaves the send unresolved.
        self._replacement_unresolved = True
        try:
            sent = await self._transport.send(request)
        except TelegramRetryAfter as error:
            limit = self._rate_limit(error, request)
            if limit is None:
                raise
            # A validated flood-control rejection confirms this send was not accepted.
            self._replacement_unresolved = False
            raise limit from None

        if not self._same_chat(sent) or sent.message_id <= 0 or sent.message_id == self._message_id:
            raise DeliveryUnconfirmed("Send response did not confirm a new message in this chat")
        self._message_id = sent.message_id
        self._replacement_unresolved = False
        return DeliveryResult(DeliveryStatus.REPLACED, self._message_id)

    def _same_chat(self, response: Message | bool) -> TypeGuard[Message]:
        return isinstance(response, Message) and response.chat.id == self._chat_id

    def _rate_limit(
        self, error: TelegramRetryAfter, request: EditMessageText | SendMessage
    ) -> DeliveryRateLimited | None:
        seconds = error.retry_after
        if error.method is not request or type(seconds) is not int or seconds <= 0:
            return None
        self._retry_at = monotonic_ns() + seconds * _NS_PER_SECOND
        return DeliveryRateLimited(seconds)
