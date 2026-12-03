"""Synthetic Telegram requests and messages. The fake never opens a connection."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.methods import EditMessageText, SendMessage
from aiogram.methods.base import TelegramMethod
from aiogram.types import Chat, Message
from parallel_bot import delivery
from parallel_bot.delivery import (
    DeliveryRateLimited,
    DeliveryResult,
    DeliveryStatus,
    DeliveryUnconfirmed,
    NavigationDelivery,
    ReplacementUnresolved,
    SendResolution,
)

CHAT = 101
ORIGINAL = 10
REPLACEMENT = 11
TEXT = "synthetic navigation <plain text>"
NOT_FOUND = "Bad Request: message to edit not found"
SENSITIVE_SENTINEL = "synthetic-sensitive-marker"


def message(message_id: int, *, chat_id: int = CHAT) -> Message:
    return Message(
        chat=Chat(id=chat_id, type="private"),
        message_id=message_id,
        date=datetime(2026, 1, 1, tzinfo=UTC),
        text=TEXT,
    )


class FakeTransport:
    def __init__(self) -> None:
        self.edits: list[EditMessageText] = []
        self.sends: list[SendMessage] = []
        self.rejected_original: str | None = None
        self.edit_error: Callable[[EditMessageText], Exception] | None = None
        self.send_error: Callable[[SendMessage], Exception] | None = None
        self.edit_reply: Message | bool | None = None
        self.send_reply = message(REPLACEMENT)
        self.send_started = asyncio.Event()
        self.release_send: asyncio.Event | None = None
        self.before_edit: Callable[[EditMessageText], Awaitable[None]] | None = None
        self.before_send: Callable[[SendMessage], Awaitable[None]] | None = None

    async def edit(self, request: EditMessageText, /) -> Message | bool:
        self.edits.append(request)
        if self.before_edit is not None:
            await self.before_edit(request)
        if self.edit_error is not None:
            raise self.edit_error(request)
        if request.message_id == ORIGINAL and self.rejected_original is not None:
            raise TelegramBadRequest(request, self.rejected_original)
        if self.edit_reply is not None:
            return self.edit_reply
        assert request.message_id is not None
        return message(request.message_id).model_copy(
            update={"text": request.text, "reply_markup": request.reply_markup}
        )

    async def send(self, request: SendMessage, /) -> Message:
        self.sends.append(request)
        self.send_started.set()
        if self.before_send is not None:
            await self.before_send(request)
        if self.release_send is not None:
            await self.release_send.wait()
        if self.send_error is not None:
            raise self.send_error(request)
        return self.send_reply

    def navigation(self) -> NavigationDelivery:
        return NavigationDelivery(self, chat_id=CHAT, message_id=ORIGINAL)


def test_edits_current_chat_message_as_plain_text() -> None:
    fake = FakeTransport()
    assert asyncio.run(fake.navigation().deliver(TEXT)) == DeliveryResult(
        DeliveryStatus.EDITED, ORIGINAL
    )
    assert [(r.chat_id, r.message_id, r.text, r.parse_mode) for r in fake.edits] == [
        (CHAT, ORIGINAL, TEXT, None)
    ]
    assert fake.sends == []


@pytest.mark.parametrize(
    "description",
    [
        "Bad Request: message is not modified",
        "Bad Request: message is not modified: specified new message content and reply markup "
        "are exactly the same as a current content and reply markup of the message",
    ],
)
def test_not_modified_is_a_noop(description: str) -> None:
    fake = FakeTransport()
    fake.rejected_original = description
    assert asyncio.run(fake.navigation().deliver(TEXT)) == DeliveryResult(
        DeliveryStatus.UNCHANGED, ORIGINAL
    )
    assert len(fake.edits) == 1
    assert fake.sends == []


@pytest.mark.parametrize("reason", [NOT_FOUND, "Bad Request: message can't be edited"])
def test_allowlisted_failure_sends_once_and_updates_edit_target(reason: str) -> None:
    async def scenario() -> None:
        fake = FakeTransport()
        fake.rejected_original = reason
        nav = fake.navigation()
        assert await nav.deliver(TEXT) == DeliveryResult(DeliveryStatus.REPLACED, REPLACEMENT)
        assert await nav.deliver("synthetic next panel") == DeliveryResult(
            DeliveryStatus.EDITED, REPLACEMENT
        )
        assert [(r.chat_id, r.text, r.parse_mode) for r in fake.sends] == [(CHAT, TEXT, None)]
        assert [r.message_id for r in fake.edits] == [ORIGINAL, REPLACEMENT]

    asyncio.run(scenario())


def test_concurrent_updates_share_one_replacement() -> None:
    async def scenario() -> None:
        fake = FakeTransport()
        fake.rejected_original = NOT_FOUND
        release = fake.release_send = asyncio.Event()
        nav = fake.navigation()
        second_started = asyncio.Event()

        async def next_update() -> DeliveryResult:
            second_started.set()
            return await nav.deliver("synthetic next panel")

        async with asyncio.TaskGroup() as tasks:
            first = tasks.create_task(nav.deliver(TEXT))
            await fake.send_started.wait()
            second = tasks.create_task(next_update())
            await second_started.wait()
            assert [r.message_id for r in fake.edits] == [ORIGINAL]
            assert len(fake.sends) == 1
            release.set()

        assert first.result() == DeliveryResult(DeliveryStatus.REPLACED, REPLACEMENT)
        assert second.result() == DeliveryResult(DeliveryStatus.EDITED, REPLACEMENT)
        assert [r.message_id for r in fake.edits] == [ORIGINAL, REPLACEMENT]
        assert len(fake.sends) == 1

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize(
    "make_error",
    [
        lambda request: TimeoutError(SENSITIVE_SENTINEL),
        lambda request: TelegramNetworkError(request, SENSITIVE_SENTINEL),
        lambda request: TelegramServerError(request, NOT_FOUND),
        lambda request: TelegramForbiddenError(request, NOT_FOUND),
        lambda request: TelegramBadRequest(request, "Bad Request: can't parse entities"),
        lambda request: TelegramBadRequest(request, "Bad Request: chat not found"),
        lambda request: TelegramBadRequest(request, f"{NOT_FOUND}: unexpected suffix"),
        lambda request: TelegramBadRequest(request, "Bad Request: message is not modified?"),
        lambda request: TelegramBadRequest(request, ""),
        lambda request: TelegramBadRequest(SendMessage(chat_id=CHAT, text=TEXT), NOT_FOUND),
        lambda request: TelegramRetryAfter(request, "invalid Retry-After", retry_after=0),
        lambda request: RuntimeError(SENSITIVE_SENTINEL),
    ],
)
def test_edit_failure_propagates_without_fallback_or_logging(
    make_error: Callable[[EditMessageText], Exception], caplog: pytest.LogCaptureFixture
) -> None:
    fake = FakeTransport()
    raised: list[Exception] = []

    def capture_error(request: EditMessageText) -> Exception:
        error = make_error(request)
        raised.append(error)
        return error

    fake.edit_error = capture_error
    with pytest.raises(Exception) as failure:
        asyncio.run(fake.navigation().deliver(TEXT))
    assert len(fake.edits) == 1
    assert failure.value is raised[0]
    assert fake.sends == []
    assert not caplog.records


@pytest.mark.parametrize(
    "reply",
    [
        True,
        False,
        message(ORIGINAL, chat_id=CHAT + 1),
        message(99),
        message(ORIGINAL).model_copy(update={"text": "stale text"}),
    ],
)
def test_malformed_edit_confirmation_never_sends(reply: Message | bool) -> None:
    fake = FakeTransport()
    fake.edit_reply = reply
    nav = fake.navigation()
    with pytest.raises(DeliveryUnconfirmed):
        asyncio.run(nav.deliver(TEXT))
    assert nav.frame_uncertain
    assert len(fake.edits) == 1
    assert fake.sends == []


@pytest.mark.parametrize("when", ["edit", "send"])
def test_rate_limit_defers_updates_until_deadline_without_retrying(
    when: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    def rate_limit[T](request: TelegramMethod[T]) -> TelegramRetryAfter:
        return TelegramRetryAfter(request, SENSITIVE_SENTINEL, retry_after=3)

    async def scenario() -> None:
        nonlocal now
        fake = FakeTransport()
        if when == "edit":
            fake.edit_error = rate_limit
        else:
            fake.rejected_original = NOT_FOUND
            fake.send_error = rate_limit
        nav = fake.navigation()
        with pytest.raises(DeliveryRateLimited) as rejected:
            await nav.deliver(TEXT)
        assert rejected.value.retry_after == 3
        assert SENSITIVE_SENTINEL not in str(rejected.value)

        now = 2_500_000_000
        with pytest.raises(DeliveryRateLimited) as waiting:
            await nav.deliver(TEXT)
        assert waiting.value.retry_after == 1
        assert len(fake.edits) == 1
        assert len(fake.sends) == (1 if when == "send" else 0)

        now = 3_000_000_000
        fake.edit_error = fake.send_error = None
        result = await nav.deliver(TEXT)
        assert len(fake.edits) == 2
        assert len(fake.sends) == (2 if when == "send" else 0)
        expected = DeliveryStatus.REPLACED if when == "send" else DeliveryStatus.EDITED
        assert result.status == expected

    asyncio.run(scenario())
    assert not caplog.records


class LateRetryAfter:
    def __init__(self, *, evidence: str = "matching") -> None:
        self.evidence = evidence
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.release = asyncio.Event()
        self.finished = asyncio.Event()

    async def __call__[Response](self, request: TelegramMethod[Response]) -> None:
        self.started.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            await self.release.wait()
        try:
            method = request.model_copy() if self.evidence == "wrong_request" else request
            seconds = 0 if self.evidence == "zero_seconds" else 3
            raise TelegramRetryAfter(method, SENSITIVE_SENTINEL, retry_after=seconds)
        finally:
            self.finished.set()


@pytest.mark.parametrize("operation", ["edit", "initial", "replacement"])
@pytest.mark.parametrize("interrupt", ["timeout", "cancelled"])
def test_late_rate_limit_blocks_mutations_until_the_monotonic_deadline(
    operation: str,
    interrupt: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    async def scenario() -> None:
        nonlocal now
        fake = FakeTransport()
        late = LateRetryAfter()
        lookups: list[SendMessage] = []
        if operation == "edit":
            fake.before_edit = late
        else:
            fake.before_send = late
        if operation == "replacement":
            fake.rejected_original = NOT_FOUND

        async def reconcile(request: SendMessage) -> SendResolution:
            lookups.append(request)
            return SendResolution.NOT_APPLIED

        nav = NavigationDelivery(
            fake,
            chat_id=CHAT,
            message_id=None if operation == "initial" else ORIGINAL,
            reconcile_send=reconcile if operation == "replacement" else None,
        )
        expire = asyncio.Event()
        deadline_signal = asyncio.create_task(expire.wait())

        async def controlled_wait[T](
            tasks: tuple[asyncio.Task[T], ...], *, timeout: float
        ) -> tuple[set[asyncio.Task[T]], set[asyncio.Task[T]]]:
            assert timeout == delivery.DEFAULT_TRANSPORT_TIMEOUT
            await asyncio.wait((*tasks, deadline_signal), return_when=asyncio.FIRST_COMPLETED)
            done = {task for task in tasks if task.done()}
            return done, set(tasks) - done

        try:
            with monkeypatch.context() as clock:
                clock.setattr(delivery, "wait", controlled_wait)
                job = asyncio.create_task(nav.deliver(TEXT))
                await late.started.wait()
                if interrupt == "timeout":
                    expire.set()
                    with pytest.raises(DeliveryUnconfirmed):
                        await job
                else:
                    job.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await job
            await late.cancelled.wait()
            assert nav.frame_uncertain
            before = (len(fake.edits), len(fake.sends))
            with pytest.raises(
                DeliveryUnconfirmed if operation == "edit" else ReplacementUnresolved
            ):
                await nav.deliver(TEXT)
            assert (len(fake.edits), len(fake.sends)) == before

            now = 1_000_000_000
            late.release.set()
            await late.finished.wait()
            fake.before_edit = fake.before_send = None

            for check_time, seconds_left in ((1_250_000_000, 3), (3_999_999_999, 1)):
                now = check_time
                with pytest.raises(DeliveryRateLimited) as waiting:
                    await nav.deliver(TEXT)
                assert waiting.value.retry_after == seconds_left
                assert SENSITIVE_SENTINEL not in str(waiting.value)
                assert (len(fake.edits), len(fake.sends)) == before
                assert not lookups

            now = 4_000_000_000
            expected = {
                "edit": DeliveryResult(DeliveryStatus.EDITED, ORIGINAL),
                "initial": DeliveryResult(DeliveryStatus.SENT, REPLACEMENT),
                "replacement": DeliveryResult(DeliveryStatus.REPLACED, REPLACEMENT),
            }
            result = await nav.deliver(TEXT)
            assert result == expected[operation]
            assert not nav.frame_uncertain and not lookups
            assert (len(fake.edits), len(fake.sends)) == (
                before[0] + (operation != "initial"),
                before[1] + (operation != "edit"),
            )
            assert (await nav.deliver(TEXT)).message_id == result.message_id
            assert fake.edits[-1].message_id == result.message_id
            assert len(fake.sends) == before[1] + (operation != "edit")
        finally:
            late.release.set()
            deadline_signal.cancel()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))
    assert not caplog.records


@pytest.mark.parametrize("operation", ["edit", "initial", "replacement"])
@pytest.mark.parametrize("evidence", ["wrong_request", "zero_seconds"])
def test_invalid_late_rate_limit_is_not_proof_a_mutation_was_rejected(
    operation: str, evidence: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: 0)

    async def scenario() -> None:
        fake = FakeTransport()
        late = LateRetryAfter(evidence=evidence)
        outcome = SendResolution.UNKNOWN
        lookups: list[SendMessage] = []
        if operation == "edit":
            fake.before_edit = late
        else:
            fake.before_send = late
        if operation == "replacement":
            fake.rejected_original = NOT_FOUND

        async def reconcile(request: SendMessage) -> SendResolution:
            lookups.append(request)
            return outcome

        nav = NavigationDelivery(
            fake,
            chat_id=CHAT,
            message_id=None if operation == "initial" else ORIGINAL,
            reconcile_send=reconcile,
        )
        job = asyncio.create_task(nav.deliver(TEXT))
        try:
            await late.started.wait()
            job.cancel()
            with pytest.raises(asyncio.CancelledError):
                await job
            await late.cancelled.wait()
        finally:
            late.release.set()
        await late.finished.wait()
        fake.before_edit = fake.before_send = None
        assert nav.frame_uncertain

        if operation == "edit":
            assert await nav.deliver(TEXT) == DeliveryResult(DeliveryStatus.EDITED, ORIGINAL)
            assert [request.message_id for request in fake.edits] == [ORIGINAL, ORIGINAL]
            assert not fake.sends and not lookups
            return

        original = fake.sends[0]
        for _ in range(2):
            with pytest.raises(ReplacementUnresolved):
                await nav.deliver(TEXT)
            assert nav.frame_uncertain
            assert len(fake.sends) == 1 and len(fake.edits) == (operation == "replacement")
        assert len(lookups) == 2 and all(request is original for request in lookups)
        outcome = SendResolution.NOT_APPLIED
        assert (await nav.deliver(TEXT)).message_id == REPLACEMENT
        assert len(fake.sends) == 2 and not nav.frame_uncertain

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize(
    "make_error",
    [
        lambda request: TimeoutError(SENSITIVE_SENTINEL),
        lambda request: TelegramNetworkError(request, SENSITIVE_SENTINEL),
        lambda request: TelegramBadRequest(request, NOT_FOUND),
        lambda request: TelegramRetryAfter(request, "invalid Retry-After", retry_after=-1),
    ],
)
def test_failed_replacement_cannot_send_twice(
    make_error: Callable[[SendMessage], Exception],
) -> None:
    async def scenario() -> None:
        fake = FakeTransport()
        fake.rejected_original = NOT_FOUND
        raised: list[Exception] = []

        def capture_error(request: SendMessage) -> Exception:
            error = make_error(request)
            raised.append(error)
            return error

        fake.send_error = capture_error
        nav = fake.navigation()
        with pytest.raises(Exception) as failure:
            await nav.deliver(TEXT)
        assert failure.value is raised[0]
        with pytest.raises(ReplacementUnresolved):
            await nav.deliver(TEXT)
        assert len(fake.edits) == len(fake.sends) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("reply", [message(0), message(ORIGINAL), message(11, chat_id=CHAT + 1)])
def test_unconfirmed_replacement_blocks_future_attempts(reply: Message) -> None:
    async def scenario() -> None:
        fake = FakeTransport()
        fake.rejected_original = NOT_FOUND
        fake.send_reply = reply
        nav = fake.navigation()
        with pytest.raises(DeliveryUnconfirmed):
            await nav.deliver(TEXT)
        with pytest.raises(ReplacementUnresolved):
            await nav.deliver(TEXT)
        assert len(fake.edits) == len(fake.sends) == 1

    asyncio.run(scenario())


def test_cancelled_replacement_blocks_future_attempts() -> None:
    async def scenario() -> None:
        fake = FakeTransport()
        fake.rejected_original = NOT_FOUND
        fake.release_send = asyncio.Event()
        nav = fake.navigation()
        task = asyncio.create_task(nav.deliver(TEXT))
        await fake.send_started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(ReplacementUnresolved):
            await nav.deliver(TEXT)
        assert len(fake.edits) == len(fake.sends) == 1

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize(("chat_id", "message_id"), [(0, 1), (CHAT, 0), (CHAT, -1)])
def test_requires_a_valid_existing_target(chat_id: int, message_id: int) -> None:
    fake = FakeTransport()
    with pytest.raises(ValueError):
        NavigationDelivery(fake, chat_id=chat_id, message_id=message_id)
    assert not fake.edits and not fake.sends


def test_blank_text_never_reaches_the_transport() -> None:
    fake = FakeTransport()
    with pytest.raises(ValueError):
        asyncio.run(fake.navigation().deliver(" \n "))
    assert not fake.edits and not fake.sends
