"""Edit-first delivery through an injected Telegram transport."""

from asyncio import Lock, Task, create_task, wait
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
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
DEFAULT_TRANSPORT_TIMEOUT = 2.0


class MessageTransport(Protocol):
    """Execute each supplied method once and propagate its original errors."""

    async def edit(self, request: EditMessageText, /) -> Message | bool: ...

    async def send(self, request: SendMessage, /) -> Message: ...


class DeliveryStatus(StrEnum):
    SENT = "sent"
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
    """The outcome of a previous send must be settled before delivering again."""


class SendRejected(Exception):
    """The fake transport guarantees that this exact send was not applied."""

    def __init__(self, request: SendMessage) -> None:
        super().__init__("The synthetic send was rejected")
        self.request = request


class SendResolution(StrEnum):
    UNKNOWN = "unknown"
    NOT_APPLIED = "not_applied"


class SendReconciler(Protocol):
    """Read the fake transport's terminal evidence for the exact original request."""

    async def __call__(self, request: SendMessage, /) -> Message | SendResolution: ...


@dataclass(slots=True)
class PendingSend:
    request: SendMessage
    attempt: Task[Message]
    lookup: Task[Message | SendResolution] | None = None


def _discard_result[T](task: Task[T]) -> None:
    if not task.cancelled():
        task.exception()


async def await_transport[T](task: Task[T], seconds: float) -> T:
    """Bound the caller's wait even if an offline transport resists cancellation."""
    try:
        done, _ = await wait((task,), timeout=seconds)
        if not done or task.cancelled():
            raise DeliveryUnconfirmed("Transport did not confirm delivery")
        return task.result()
    finally:
        if task.done():
            _discard_result(task)
        else:
            task.cancel()
            task.add_done_callback(_discard_result)


def _retry_seconds(error: TelegramRetryAfter, request: EditMessageText | SendMessage) -> int | None:
    seconds = error.retry_after
    if error.method is not request or type(seconds) is not int or seconds <= 0:
        return None
    return seconds


class NavigationDelivery:
    """One event-loop instance for a navigation message in a regular chat.

    Reuse it for updates. An unconfirmed send blocks further mutations until the
    injected reconciler supplies terminal evidence for the original request.
    """

    def __init__(
        self,
        transport: MessageTransport,
        *,
        chat_id: int,
        message_id: int | None = None,
        reconcile_send: SendReconciler | None = None,
        transport_timeout: float = DEFAULT_TRANSPORT_TIMEOUT,
    ) -> None:
        if type(chat_id) is not int or chat_id == 0:
            raise ValueError("A nonzero numeric chat ID is required")
        if message_id is not None and (type(message_id) is not int or message_id <= 0):
            raise ValueError("An existing message ID must be positive")
        if not isfinite(transport_timeout) or transport_timeout <= 0:
            raise ValueError("Transport timeout must be finite and positive")
        self._transport = transport
        self._chat_id = chat_id
        self._message_id = message_id
        self._reconcile_send = reconcile_send
        self._transport_timeout = transport_timeout
        self._lock = Lock()
        self._retry_at = 0
        self._pending_send: PendingSend | None = None
        self._edit_attempt: Task[Message | bool] | None = None
        self._edit_uncertain = False

    @property
    def frame_uncertain(self) -> bool:
        return self._edit_uncertain or self._pending_send is not None

    @property
    def settled(self) -> bool:
        """Return whether delivery has no unfinished operation or recovery state."""
        return (
            not self._lock.locked()
            and not self.frame_uncertain
            and (self._edit_attempt is None or self._edit_attempt.done())
            and self._retry_at <= monotonic_ns()
        )

    async def deliver(
        self, text: str, *, reply_markup: InlineKeyboardMarkup | None = None
    ) -> DeliveryResult:
        """Make at most one reconciliation read, one edit and one send per call."""
        if not text.strip():
            raise ValueError("Navigation message text is required")

        async with self._lock:
            remaining = self._retry_at - monotonic_ns()
            if remaining > 0:
                raise DeliveryRateLimited((remaining + _NS_PER_SECOND - 1) // _NS_PER_SECOND)
            if self._pending_send is not None:
                await self._settle_send(self._pending_send)
            if self._message_id is not None:
                result = await self._edit(self._message_id, text, reply_markup)
                if result is not None:
                    return result
            return await self._send(text, reply_markup)

    async def _edit(
        self, message_id: int, text: str, reply_markup: InlineKeyboardMarkup | None
    ) -> DeliveryResult | None:
        if self._edit_attempt is not None and not self._edit_attempt.done():
            raise DeliveryUnconfirmed("The previous edit is still in progress")
        request = EditMessageText(
            chat_id=self._chat_id,
            message_id=message_id,
            text=text,
            parse_mode=None,
            reply_markup=reply_markup,
        )
        was_uncertain = self._edit_uncertain
        self._edit_uncertain = True
        self._edit_attempt = create_task(self._mutate(request, self._transport.edit))
        try:
            edited = await await_transport(self._edit_attempt, self._transport_timeout)
        except TelegramRetryAfter as error:
            seconds = _retry_seconds(error, request)
            if seconds is None:
                raise
            self._edit_uncertain = was_uncertain
            raise DeliveryRateLimited(seconds) from None
        except TelegramBadRequest as error:
            if error.method is not request or not isinstance(error.message, str):
                raise
            if error.message in _NOT_MODIFIED:
                self._edit_uncertain = False
                return DeliveryResult(DeliveryStatus.UNCHANGED, message_id)
            if error.message in _EDIT_UNAVAILABLE:
                return None
            raise

        if (
            not self._same_chat(edited)
            or edited.message_id != message_id
            or edited.text != request.text
            or edited.reply_markup != request.reply_markup
        ):
            raise DeliveryUnconfirmed("Edit response did not confirm the target message")
        self._edit_uncertain = False
        return DeliveryResult(DeliveryStatus.EDITED, message_id)

    async def _send(self, text: str, reply_markup: InlineKeyboardMarkup | None) -> DeliveryResult:
        request = SendMessage(
            chat_id=self._chat_id, text=text, parse_mode=None, reply_markup=reply_markup
        )
        status = DeliveryStatus.SENT if self._message_id is None else DeliveryStatus.REPLACED
        pending = self._pending_send = PendingSend(
            request, create_task(self._mutate(request, self._transport.send))
        )
        try:
            sent = await await_transport(pending.attempt, self._transport_timeout)
        except SendRejected as error:
            if error.request is request:
                self._pending_send = None
            raise
        except TelegramRetryAfter as error:
            seconds = _retry_seconds(error, request)
            if seconds is None:
                raise
            self._pending_send = None
            raise DeliveryRateLimited(seconds) from None
        return DeliveryResult(status, self._confirm_send(sent, request))

    async def _mutate[Request: EditMessageText | SendMessage, Result](
        self, request: Request, execute: Callable[[Request], Awaitable[Result]]
    ) -> Result:
        try:
            return await execute(request)
        except TelegramRetryAfter as error:
            seconds = _retry_seconds(error, request)
            if seconds is not None:
                # Record the deadline before the attempt completes, even if its waiter left.
                self._retry_at = max(self._retry_at, monotonic_ns() + seconds * _NS_PER_SECOND)
            raise

    async def _settle_send(self, pending: PendingSend) -> None:
        attempt = pending.attempt
        if attempt.done() and not attempt.cancelled():
            error = attempt.exception()
            if (
                isinstance(error, TelegramRetryAfter)
                and _retry_seconds(error, pending.request) is not None
            ):
                # The cooldown has elapsed and this exact request was rejected.
                self._pending_send = None
                return
        if (
            self._reconcile_send is None
            or not attempt.done()
            or (pending.lookup is not None and not pending.lookup.done())
        ):
            raise ReplacementUnresolved("Confirm the previous send before delivering again")
        pending.lookup = create_task(self._reconcile_send(pending.request))
        outcome = await await_transport(pending.lookup, self._transport_timeout)
        if outcome is SendResolution.NOT_APPLIED:
            self._pending_send = None
        elif isinstance(outcome, Message):
            self._confirm_send(outcome, pending.request)
            # Only the new edit can confirm which frame is active for this call.
            self._edit_uncertain = True
        else:
            raise ReplacementUnresolved("Confirm the previous send before delivering again")

    def _confirm_send(self, sent: Message, request: SendMessage) -> int:
        if (
            not self._same_chat(sent)
            or sent.message_id <= 0
            or sent.message_id == self._message_id
            or sent.text != request.text
            or sent.reply_markup != request.reply_markup
        ):
            raise DeliveryUnconfirmed("Send response did not confirm the requested chat message")
        self._message_id = sent.message_id
        self._pending_send = None
        self._edit_uncertain = False
        return sent.message_id

    def _same_chat(self, response: Message | bool) -> TypeGuard[Message]:
        return (
            isinstance(response, Message)
            and response.chat.id == self._chat_id
            and (self._chat_id < 0 or response.chat.type == "private")
        )
