"""Route synthetic updates through aiogram with a recording offline transport."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import count
from time import monotonic
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from parallel_bot import delivery, navigation, screens
from parallel_bot.copy import COPY
from parallel_bot.delivery import SendRejected, SendResolution
from parallel_bot.fixtures import FixtureSource, Quote, QuoteSource, QuoteUnavailable, Selection
from parallel_bot.navigation import (
    DEFAULT_MAX_ACK_TASKS,
    DEFAULT_MAX_HANDLERS,
    DEFAULT_MAX_HANDLERS_PER_SESSION,
    DEFAULT_MAX_READ_TASKS,
    DEFAULT_MAX_SESSIONS,
    BotNavigation,
)
from parallel_bot.onboarding import (
    ChannelOnboarding,
    Membership,
    MembershipFixtures,
    MembershipSource,
)
from parallel_bot.payment_history import (
    MAX_MINOR_UNITS,
    MAX_PAYMENT_RECORDS,
    PaymentHistory,
    PaymentHistorySource,
    PaymentRecord,
    PaymentStatus,
    SampleAmount,
    SampleCurrency,
    valid_payment_history,
)
from parallel_bot.registered_devices import (
    DeviceInventory,
    DevicePlatform,
    DeviceSnapshot,
    DeviceSource,
    RegisteredDevice,
    valid_devices,
)
from parallel_bot.router import create_router
from parallel_bot.screens import Frame, Screen, View, render
from parallel_bot.subscription import (
    MAX_BYTES,
    SubscriptionSnapshot,
    SubscriptionSource,
    SubscriptionStatus,
    UsageMeasurement,
)
from parallel_bot.trial import TrialSnapshot, TrialSource, TrialStatus

OWNER = 101
DATE = datetime(2026, 1, 1, tzinfo=UTC)


def user(user_id: int = OWNER, language: str | None = "en") -> User:
    return User(id=user_id, is_bot=False, first_name="Synthetic", language_code=language)


def message(message_id: int, chat_id: int = OWNER, **fields: object) -> Message:
    return Message.model_validate(
        {
            "message_id": message_id,
            "date": DATE,
            "chat": Chat(id=chat_id, type="private"),
            **fields,
        }
    )


class FakeTransport:
    def __init__(self) -> None:
        self.sends: list[SendMessage] = []
        self.edits: list[EditMessageText] = []
        self.answers: list[AnswerCallbackQuery] = []
        self.messages: dict[int, Message] = {}
        self.ids = count(10)
        self.deleted: set[int] = set()
        self.wrong_chat = False
        self.applied_sends: dict[int, Message] = {}
        self.send_resolutions: dict[int, Message | SendResolution] = {}
        self.lookups: list[SendMessage] = []
        self.before_send: Callable[[SendMessage], Awaitable[None]] | None = None
        self.after_send: Callable[[SendMessage], Awaitable[None]] | None = None
        self.before_edit: Callable[[EditMessageText], Awaitable[None]] | None = None
        self.after_edit: Callable[[EditMessageText], Awaitable[None]] | None = None
        self.on_answer: Callable[[AnswerCallbackQuery], Awaitable[None]] | None = None
        self.before_lookup: Callable[[SendMessage], Awaitable[None]] | None = None

    async def send(self, request: SendMessage, /) -> Message:
        self.sends.append(request)
        if self.before_send is not None:
            await self.before_send(request)
        assert isinstance(request.chat_id, int)
        chat_id = request.chat_id + 1 if self.wrong_chat else request.chat_id
        sent = message(
            next(self.ids), chat_id, text=request.text, reply_markup=request.reply_markup
        )
        self.messages[chat_id] = sent
        self.applied_sends[id(request)] = sent
        if self.after_send is not None:
            await self.after_send(request)
        return sent

    async def reconcile_send(self, request: SendMessage, /) -> Message | SendResolution:
        self.lookups.append(request)
        if self.before_lookup is not None:
            await self.before_lookup(request)
        return self.send_resolutions.get(id(request), SendResolution.UNKNOWN)

    async def edit(self, request: EditMessageText, /) -> Message:
        self.edits.append(request)
        if self.before_edit is not None:
            await self.before_edit(request)
        assert isinstance(request.chat_id, int) and request.message_id is not None
        if request.message_id in self.deleted:
            raise TelegramBadRequest(request, "Bad Request: message to edit not found")
        changed = message(
            request.message_id,
            request.chat_id,
            text=request.text,
            reply_markup=request.reply_markup,
        )
        self.messages[request.chat_id] = changed
        if self.after_edit is not None:
            await self.after_edit(request)
        return changed

    async def answer(self, request: AnswerCallbackQuery, /) -> None:
        self.answers.append(request)
        if self.on_answer is not None:
            await self.on_answer(request)


class Harness:
    def __init__(
        self,
        source: QuoteSource | None = None,
        *,
        onboarding: ChannelOnboarding | None = None,
        membership: MembershipSource | None = None,
        subscription: SubscriptionSource | None = None,
        devices: DeviceSource | None = None,
        payments: PaymentHistorySource | None = None,
        trial: TrialSource | None = None,
        timeout: float = 2.0,
        transport_timeout: float = delivery.DEFAULT_TRANSPORT_TIMEOUT,
        max_sessions: int = DEFAULT_MAX_SESSIONS,
        max_ack_tasks: int = DEFAULT_MAX_ACK_TASKS,
        max_read_tasks: int = DEFAULT_MAX_READ_TASKS,
        max_handlers: int = DEFAULT_MAX_HANDLERS,
        max_handlers_per_session: int = DEFAULT_MAX_HANDLERS_PER_SESSION,
        idle_timeout: float | None = None,
        idle_clock: Callable[[], float] = monotonic,
    ) -> None:
        self.transport = FakeTransport()
        self.bot = Mock(spec=Bot, id=500)
        self.bot.usernames = AsyncMock(return_value=["synthetic_bot"])
        self.dispatcher = Dispatcher(disable_fsm=True)
        self.navigation = BotNavigation(
            self.transport,
            source,
            onboarding=onboarding,
            membership_source=membership,
            subscription_source=subscription,
            device_source=devices,
            payment_history_source=payments,
            trial_source=trial,
            read_timeout=timeout,
            reconcile_send=self.transport.reconcile_send,
            transport_timeout=transport_timeout,
            max_sessions=max_sessions,
            max_ack_tasks=max_ack_tasks,
            max_read_tasks=max_read_tasks,
            max_handlers=max_handlers,
            max_handlers_per_session=max_handlers_per_session,
            idle_timeout=idle_timeout,
            idle_clock=idle_clock,
        )
        self.dispatcher.include_router(create_router(navigation=self.navigation))
        self.ids = count(1000)

    def current(self, owner: int = OWNER) -> Message:
        return self.transport.messages[owner]

    def text(self, owner: int = OWNER) -> str:
        current = self.current(owner)
        assert current.text is not None
        return current.text

    def labels(self) -> list[list[str]]:
        markup = self.current().reply_markup
        assert markup is not None
        return [[button.text for button in row] for row in markup.inline_keyboard]

    async def start(self, actor: User | None = None, *, chat_id: int | None = None) -> None:
        actor = actor or user()
        incoming = message(1, chat_id or actor.id, from_user=actor, text="/start")
        await self.dispatcher.feed_update(
            self.bot, Update(update_id=next(self.ids), message=incoming)
        )

    def tap(self, label: str, *, actor: User | None = None) -> CallbackQuery:
        actor = actor or user()
        current = self.current(actor.id)
        assert current.reply_markup is not None
        buttons = [
            b for row in current.reply_markup.inline_keyboard for b in row if b.text == label
        ]
        assert len(buttons) == 1
        data = buttons[0].callback_data
        assert data is not None and 1 <= len(data.encode()) <= 64
        return CallbackQuery(
            id=str(next(self.ids)),
            from_user=actor,
            chat_instance="demo",
            data=data,
            message=current,
        )

    async def feed(self, query: CallbackQuery) -> None:
        await self.dispatcher.feed_update(
            self.bot,
            Update(update_id=next(self.ids), callback_query=query),
        )

    async def press(self, label: str) -> None:
        await self.feed(self.tap(label))

    async def terms(self) -> None:
        await self.press("My subscription")
        await self.press("Configure subscription")

    async def open_languages(self) -> None:
        await self.press("Мой профиль")
        await self.press("Язык интерфейса")

    async def start_english(self) -> None:
        await self.start()
        await self.open_languages()
        await self.press("English")
        await self.press("Back")


@pytest.mark.parametrize("telegram_locale", ["en-GB", "ru_RU", "ar-EG", "fr", None])
def test_first_start_opens_russian_main_menu(telegram_locale: str | None) -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start(user(language=telegram_locale))
        assert h.text().split("\n\n")[-1] == "Главное меню"
        assert h.labels() == [
            ["Моя подписка"],
            ["Мой профиль", "Реферальная программа"],
            ["Помощь", "Статус подключения"],
        ]
        assert len(h.transport.sends) == 1 and not h.transport.edits

    asyncio.run(scenario())


def test_language_selection_back_and_session_ownership() -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start()
        await h.open_languages()
        assert h.labels() == [["Русский", "English", "العربية"], ["Назад"]]
        stale_choice = h.tap("English")
        await h.press("Назад")
        assert "Язык: русский" in h.text()
        assert h.labels() == [["Язык интерфейса"], ["История платежей"], ["Уведомления"], ["Назад"]]
        await h.feed(stale_choice)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        await h.press("Язык интерфейса")
        await h.press("العربية")
        assert "اللغة: العربية" in h.text()

        await h.start(user(OWNER + 1, language="ar"))
        assert "Главное меню" in h.text(OWNER + 1)
        assert "ملفي الشخصي" in h.text()

        await h.press("لغة الواجهة")
        await h.press("Русский")
        assert "Язык: русский" in h.text()
        await h.press("Язык интерфейса")
        await h.press("English")
        assert "Language: English" in h.text()
        await h.start(user(language="ru"))
        assert "Main menu" in h.text()
        assert all(edit.message_id == h.current().message_id for edit in h.transport.edits)
        assert len(h.transport.sends) == 2

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("language_button", "localized", "term", "slot", "expected"),
    [
        ("English", "en", "360 days", "10", "Devices: 10"),
        ("Русский", "ru", "360 дней", "10", "Устройства: 10"),
        ("العربية", "ar", "٣٦٠ يومًا", "١٠", "الأجهزة: ١٠"),
    ],
)
def test_menu_routes_and_keyboard_localization(
    language_button: str,
    localized: str,
    term: str,
    slot: str,
    expected: str,
) -> None:
    async def scenario() -> None:
        h = Harness()
        labels = COPY[localized]
        assert set(labels) == set(COPY["en"])
        await h.start()
        await h.open_languages()
        await h.press(language_button)
        assert labels["profile_text"] in h.text()
        await h.press(labels["back"])
        original = h.current().message_id
        for panel in ("profile", "referral", "help", "connection"):
            assert labels["home"] in h.text()
            await h.press(labels[panel])
            assert labels[f"{panel}_text"] in h.text()
            if panel == "referral":
                assert "https://example.invalid/invite/pv-demo" in h.text()
            await h.press(labels["back"])
        await h.press(labels["subscription"])
        assert labels["status"] in h.text()
        await h.press(labels["configure"])
        assert (
            h.labels()[0]
            == (
                {
                    "en": ["30 days", "90 days", "180 days", "360 days"],
                    "ru": ["30 дней", "90 дней", "180 дней", "360 дней"],
                    "ar": ["٣٠ يومًا", "٩٠ يومًا", "١٨٠ يومًا", "٣٦٠ يومًا"],
                }[localized]
            )
        )
        await h.press(term)
        assert h.labels()[:2] == (
            [list("١٢٣٤٥"), [*"٦٧٨٩", "١٠"]]
            if localized == "ar"
            else [list("12345"), [*"6789", "10"]]
        )
        await h.press(slot)
        assert expected in h.text() and term in h.text()
        assert h.text().count(labels["unconfigured"]) == 2
        await h.press(labels["back"])
        assert labels["devices"] in h.text()
        await h.press(labels["back"])
        assert labels["terms"] in h.text()
        await h.start(user(language="fr"))
        assert labels["home"] in h.text()
        assert labels["interface_language"] not in {button for row in h.labels() for button in row}
        assert len(h.transport.sends) == 1
        assert all(edit.message_id == original and edit.reply_markup for edit in h.transport.edits)

    asyncio.run(scenario())


def test_callback_owner_current_message_payload_and_duplicate_validation() -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start(user(OWNER + 1), chat_id=OWNER)
        assert not h.transport.sends
        await h.start()
        await h.start(user(OWNER + 1))
        action = h.tap("Моя подписка")
        invalid: list[dict[str, object]] = [
            {"from_user": user(OWNER + 1)},
            {"message": h.current(OWNER + 1), "from_user": user(OWNER + 1)},
            {"message": message(999)},
            {"message": None, "inline_message_id": "synthetic-inline"},
            {"data": "pv:" + "8" * 65},
            {"data": "pv:term:365"},
        ]
        for fields in invalid:
            await h.feed(action.model_copy(update=fields))
        assert not h.transport.edits
        assert [answer.text for answer in h.transport.answers] == [COPY["ru"]["stale"]] * len(
            invalid
        )
        await asyncio.gather(h.feed(action), h.feed(action))
        assert len(h.transport.edits) == 1
        assert [answer.text for answer in h.transport.answers[-2:]] == [None, COPY["ru"]["stale"]]
        assert "Главное меню" in h.text(OWNER + 1)

    asyncio.run(scenario())


def test_replacement_delivers_keyboard_and_rebinds_callbacks() -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start()
        original = h.current().message_id
        h.transport.deleted.add(original)
        await h.press("Моя подписка")
        replacement = h.current().message_id
        assert replacement != original and len(h.transport.sends) == 2
        assert h.transport.sends[-1].reply_markup == h.current().reply_markup
        configure = h.tap("Настроить подписку")
        await h.feed(configure.model_copy(update={"message": message(original)}))
        assert len(h.transport.edits) == 1
        await h.feed(configure)
        assert [edit.message_id for edit in h.transport.edits] == [original, replacement]
        assert len(h.transport.sends) == 2

    asyncio.run(scenario())


def test_unconfirmed_initial_send_does_not_send_twice() -> None:
    async def scenario() -> None:
        h = Harness()
        h.transport.wrong_chat = True
        await h.start()
        await asyncio.gather(h.start(), h.start())
        assert len(h.transport.sends) == 1
        assert len(h.transport.lookups) == 2
        assert not h.transport.edits and OWNER not in h.transport.messages

    asyncio.run(scenario())


@pytest.mark.parametrize("rejection", ["refused", "rate_limited", "mismatched"])
def test_initial_retry_requires_a_definite_rejection(
    rejection: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    async def deny(request: SendMessage) -> None:
        if rejection == "rate_limited":
            raise TelegramRetryAfter(request, "synthetic-private-details", retry_after=3)
        related_request = request if rejection == "refused" else request.model_copy()
        raise SendRejected(related_request)

    async def scenario() -> None:
        nonlocal now
        h = Harness()
        h.transport.before_send = deny
        await h.start(user(language="ar"))
        assert len(h.transport.sends) == 1 and not h.transport.applied_sends
        h.transport.before_send = None

        if rejection == "rate_limited":
            now = 2_999_999_999
            await h.start()
            assert len(h.transport.sends) == 1 and not h.transport.lookups
            now = 3_000_000_000

        await asyncio.gather(h.start(), h.start())
        if rejection == "mismatched":
            assert len(h.transport.sends) == 1 and not h.transport.applied_sends
            assert len(h.transport.lookups) == 2
            assert all(request is h.transport.sends[0] for request in h.transport.lookups)
            return
        assert len(h.transport.sends) == 2 and len(h.transport.applied_sends) == 1
        assert [edit.message_id for edit in h.transport.edits] == [h.current().message_id]
        assert not h.transport.lookups
        assert "Главное меню" in h.text()

    asyncio.run(scenario())
    assert "synthetic-private-details" not in caplog.text


@pytest.mark.parametrize("path", ["initial", "replacement"])
def test_ambiguous_send_reconciles_exact_message_without_resending(path: str) -> None:
    async def lose_response(request: SendMessage) -> None:
        raise TelegramNetworkError(request, "synthetic response lost after applying send")

    async def scenario() -> None:
        h = Harness()
        original_callback = None
        if path == "replacement":
            await h.start()
            original_callback = h.tap("Моя подписка")
            h.transport.deleted.add(h.current().message_id)
        h.transport.after_send = lose_response
        if original_callback is None:
            await h.start()
        else:
            await h.feed(original_callback)

        pending = h.transport.sends[-1]
        applied = h.current()
        unconfirmed = h.tap("Мой профиль" if path == "initial" else "Настроить подписку")
        sent_count = len(h.transport.sends)
        edit_count = len(h.transport.edits)
        await h.feed(unconfirmed)
        if original_callback is not None:
            await h.feed(original_callback)
        await h.start()
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        assert len(h.transport.edits) == edit_count

        for mismatched in (
            applied.model_copy(update={"reply_markup": None}),
            applied.model_copy(update={"text": "unrelated synthetic message"}),
            applied.model_copy(update={"chat": Chat(id=OWNER + 1, type="private")}),
            applied.model_copy(update={"message_id": 0}),
        ):
            h.transport.send_resolutions[id(pending)] = mismatched
            await h.start()
        assert len(h.transport.sends) == sent_count
        assert len(h.transport.edits) == edit_count
        assert len(h.transport.lookups) == 5
        assert all(request is pending for request in h.transport.lookups)

        h.transport.send_resolutions[id(pending)] = h.transport.applied_sends[id(pending)]
        await h.start()
        assert h.current().message_id == applied.message_id
        assert "Главное меню" in h.text()
        assert h.transport.edits[-1].message_id == applied.message_id
        await h.feed(unconfirmed)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        await h.press("Помощь")
        assert COPY["ru"]["help_text"] in h.text()
        assert len(h.transport.sends) == sent_count

    asyncio.run(scenario())


def test_authoritative_no_send_permits_one_retry() -> None:
    async def fail_before_applying(_: SendMessage) -> None:
        raise TimeoutError("synthetic result unknown to caller")

    async def scenario() -> None:
        h = Harness()
        h.transport.before_send = fail_before_applying
        await h.start()
        h.transport.before_send = None
        await h.start()
        assert len(h.transport.sends) == 1 and not h.transport.applied_sends
        original = h.transport.sends[0]
        h.transport.send_resolutions[id(original)] = SendResolution.NOT_APPLIED
        await asyncio.gather(h.start(), h.start())
        assert len(h.transport.sends) == len(h.transport.lookups) == 2
        assert all(request is original for request in h.transport.lookups)
        assert len(h.transport.applied_sends) == len(h.transport.edits) == 1
        assert "Главное меню" in h.text()

    asyncio.run(scenario())


class PausedAttempt:
    """Emulate a transport call that finishes only after cancellation was delivered."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.release = asyncio.Event()
        self.finished = asyncio.Event()

    async def __call__(self, _: object) -> None:
        self.entered.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            await self.release.wait()
        finally:
            self.finished.set()


@pytest.mark.parametrize("interrupt", ["deadline", "caller_cancelled"])
def test_unfinished_send_and_lookup_cannot_enable_another_send(interrupt: str) -> None:
    async def scenario() -> None:
        h = Harness(transport_timeout=0.01 if interrupt == "deadline" else 1.0)
        paused = PausedAttempt()
        h.transport.after_send = paused
        start = asyncio.create_task(h.start())
        try:
            await paused.entered.wait()
            if interrupt == "caller_cancelled":
                start.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await start
            else:
                await start
            await paused.cancelled.wait()
            await h.start()
            assert len(h.transport.sends) == len(h.transport.applied_sends) == 1
            assert not h.transport.lookups and not h.transport.edits
        finally:
            paused.release.set()
        await paused.finished.wait()

        original = h.transport.sends[0]
        h.transport.send_resolutions[id(original)] = h.transport.applied_sends[id(original)]
        lookup = PausedAttempt()
        h.transport.before_lookup = lookup
        retry = asyncio.create_task(h.start())
        try:
            await lookup.entered.wait()
            retry.cancel()
            with pytest.raises(asyncio.CancelledError):
                await retry
            await lookup.cancelled.wait()
            await h.start()
            assert len(h.transport.lookups) == 1 and not h.transport.edits
        finally:
            lookup.release.set()
        await lookup.finished.wait()

        h.transport.before_lookup = None
        await h.start()
        assert len(h.transport.lookups) == 2 and len(h.transport.edits) == 1
        assert len(h.transport.sends) == 1 and "Главное меню" in h.text()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_ambiguous_edit_retires_both_keyboards_and_keeps_the_saved_language() -> None:
    async def lose_response(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic response lost after applying edit")

    async def scenario() -> None:
        h = Harness()
        await h.start()
        await h.open_languages()
        original = h.current().message_id
        old_choice = h.tap("العربية")
        h.transport.after_edit = lose_response
        await h.press("English")
        assert "Language: English" in h.text()
        new_choice = h.tap("Back")
        edit_count = len(h.transport.edits)
        await h.feed(old_choice)
        await h.feed(new_choice)
        assert len(h.transport.edits) == edit_count
        assert [a.text for a in h.transport.answers[-2:]] == [COPY["ru"]["stale"]] * 2

        h.transport.after_edit = None
        await h.start()
        assert h.current().message_id == original and "Главное меню" in h.text()
        await h.press("Моя подписка")
        assert COPY["ru"]["status"] in h.text()
        assert len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_late_edit_cannot_overlap_recovery_edit() -> None:
    async def scenario() -> None:
        h = Harness(transport_timeout=0.01)
        await h.start()
        original = h.current().message_id
        paused = PausedAttempt()
        h.transport.before_edit = paused
        try:
            await h.press("Мой профиль")
            await paused.cancelled.wait()
            assert "Главное меню" in h.text()
            await h.start()
            assert len(h.transport.edits) == 1
        finally:
            paused.release.set()
        await paused.finished.wait()
        assert "Мой профиль" in h.text()
        late_choice = h.tap("Язык интерфейса")
        await h.feed(late_choice)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        h.transport.before_edit = None
        await h.start()
        assert h.current().message_id == original and "Главное меню" in h.text()
        assert len(h.transport.edits) == 2 and len(h.transport.sends) == 1

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("kind", ["error", "deadline", "transport_cancelled"])
def test_failed_acknowledgement_never_replays_navigation(
    kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(_: AnswerCallbackQuery) -> None:
        if kind == "error":
            raise RuntimeError("synthetic-private-details")
        if kind == "transport_cancelled":
            raise asyncio.CancelledError
        await asyncio.Event().wait()

    async def scenario() -> None:
        h = Harness(transport_timeout=0.01)
        await h.start()
        h.transport.on_answer = fail
        callback = h.tap("Моя подписка")
        for _ in range(3):
            await h.feed(callback)
        assert COPY["ru"]["status"] in h.text()
        assert len(h.transport.sends) == len(h.transport.edits) == 1
        assert [answer.text for answer in h.transport.answers] == [
            None,
            COPY["ru"]["stale"],
            COPY["ru"]["stale"],
        ]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))
    assert "synthetic-private-details" not in caplog.text


def test_caller_cancellation_during_acknowledgement_leaves_frame_current() -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start()
        h.transport.on_answer = paused = PausedAttempt()
        callback = h.tap("Мой профиль")
        press = asyncio.create_task(h.feed(callback))
        try:
            await paused.entered.wait()
            press.cancel()
            with pytest.raises(asyncio.CancelledError):
                await press
            await paused.cancelled.wait()
            assert not h.transport.edits
        finally:
            paused.release.set()
        await paused.finished.wait()
        h.transport.on_answer = None
        await h.feed(callback)
        assert COPY["ru"]["profile_text"] in h.text()
        assert len(h.transport.edits) == len(h.transport.sends) == 1

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_all_subscription_choices_and_labeled_sample() -> None:
    async def scenario() -> None:
        h = Harness(FixtureSource(sample_quote=True))
        await h.start_english()
        await h.terms()
        for days in (30, 90, 180, 360):
            await h.press(f"{days} days")
            for devices in range(1, 11):
                await h.press(str(devices))
                assert f"Term: {days} days\nDevices: {devices}\n" in h.text()
                if (days, devices) == (90, 3):
                    assert "56.78 USD" in h.text() and "123 GB" in h.text()
                    assert COPY["en"]["sample"] in h.text()
                else:
                    assert h.text().count("Not configured") == 2
                await h.press("Change devices" if devices < 10 else "Change term")
        assert len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_a_delayed_quote_cannot_replace_a_new_summary() -> None:
    class Deferred(QuoteSource):
        def __init__(self) -> None:
            self.waiting = asyncio.Event()
            self.cancelled = asyncio.Event()
            self.finish = asyncio.Event()

        async def read_quote(self, selection: Selection, /) -> Quote:
            if selection.devices == 1:
                self.waiting.set()
                try:
                    await self.finish.wait()
                except asyncio.CancelledError:
                    self.cancelled.set()
                    await self.finish.wait()
                return Quote(selection, price="superseded fixture")
            return Quote(selection, price="current fixture")

    async def scenario() -> None:
        source = Deferred()
        h = Harness(source)
        await h.start_english()
        await h.terms()
        await h.press("90 days")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press("1"))
            await source.waiting.wait()
            assert "Loading the quote" in h.text()
            await h.press("Change devices")
            await source.cancelled.wait()
            await h.press("10")
            edits = len(h.transport.edits)
            assert "current fixture" in h.text() and "Devices: 10" in h.text()
            source.finish.set()
        assert len(h.transport.edits) == edits
        assert all("superseded fixture" not in (edit.text or "") for edit in h.transport.edits)

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_mismatched_and_unavailable_quote_recover_via_retry() -> None:
    class Intermittent(QuoteSource):
        def __init__(self) -> None:
            self.reads: list[Selection] = []

        async def read_quote(self, selection: Selection, /) -> Quote:
            self.reads.append(selection)
            if len(self.reads) == 1:
                return Quote(Selection(30, 1), price="wrong selection")
            if len(self.reads) == 2:
                raise QuoteUnavailable
            return Quote(selection)

    async def scenario() -> None:
        source = Intermittent()
        h = Harness(source)
        await h.start_english()
        await h.terms()
        await h.press("180 days")
        await h.press("4")
        for _ in range(2):
            assert COPY["en"]["quote_failure"] in h.text()
            await h.press("Retry quote")
        assert h.text().count("Not configured") == 2
        assert source.reads == [Selection(180, 4)] * 3
        assert all("wrong selection" not in (edit.text or "") for edit in h.transport.edits)

    asyncio.run(scenario())


class MutableMembership:
    def __init__(self, state: Membership) -> None:
        self.state = state
        self.reads: list[int] = []

    async def read_membership(self, user_id: int) -> Membership:
        self.reads.append(user_id)
        return self.state


def test_disabled_and_existing_customer_access_without_membership() -> None:
    async def scenario() -> None:
        source = MutableMembership(Membership.NOT_MEMBER)
        disabled = Harness(membership=source)
        await disabled.start()
        assert "Главное меню" in disabled.text() and not disabled.transport.edits

        customer = Harness(
            onboarding=ChannelOnboarding(enabled=True, existing_customers=frozenset({OWNER})),
            membership=source,
        )
        await customer.start(user(language="ar"))
        await customer.press("Моя подписка")
        assert COPY["ru"]["status"] in customer.text()
        await customer.press("Настроить подписку")
        await customer.press("90 дней")
        await customer.press("3")
        assert "Устройства: 3" in customer.text()
        await customer.press("Главное меню")
        await customer.press("Помощь")
        assert COPY["ru"]["support_requests"] in customer.text()
        await customer.start()
        assert "Главное меню" in customer.text()
        assert source.reads == []

    asyncio.run(scenario())


def test_verified_first_start_enters_home_and_returning_session_is_not_rechecked() -> None:
    async def scenario() -> None:
        source = MutableMembership(Membership.MEMBER)
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=source)
        await h.start(user(language="en"))
        assert "Главное меню" in h.text() and len(h.transport.sends) == 1
        await h.open_languages()
        await h.press("English")
        source.state = Membership.NOT_MEMBER
        await h.start(user(language="ar"))
        assert "Main menu" in h.text()
        assert source.reads == [OWNER]

    asyncio.run(scenario())


def test_membership_statuses_help_back_and_explicit_recheck() -> None:
    async def scenario() -> None:
        source = MutableMembership(Membership.NOT_MEMBER)
        config = ChannelOnboarding(enabled=True, channel_url="https://offline.invalid/channel")
        h = Harness(onboarding=config, membership=source)
        await h.start(user(language="ar"))
        ru = COPY["ru"]
        assert ru["membership_not_member"] in h.text()
        keyboard = h.current().reply_markup
        assert keyboard is not None
        join = keyboard.inline_keyboard[0][0]
        assert join.text == "Подписаться на канал" and join.url == config.channel_url
        assert join.callback_data is None
        assert h.labels() == [["Подписаться на канал"], ["Проверить подписку"], ["Помощь", "Назад"]]

        old_check = h.tap("Проверить подписку")
        reads = len(source.reads)
        await h.press("Помощь")
        assert ru["membership_help"] in h.text() and ru["support_requests"] in h.text()
        await h.press("Назад")
        assert ru["membership"] in h.text()
        await h.feed(old_check)
        assert len(source.reads) == reads and h.transport.answers[-1].text == ru["stale"]
        await h.press("Назад")
        assert ru["membership_pause"] in h.text()
        await h.press("Помощь")
        await h.press("Назад")
        assert ru["membership_pause"] in h.text()
        await h.press("Вернуться к проверке подписки")
        assert ru["membership_not_member"] in h.text()
        for state in (Membership.PENDING, Membership.UNKNOWN, Membership.UNAVAILABLE):
            source.state = state
            await h.press("Проверить подписку")
            assert ru[f"membership_{state}"] in h.text()
            assert "Моя подписка" not in {button for row in h.labels() for button in row}
        source.state = Membership.MEMBER
        await h.press("Проверить подписку")
        assert "Главное меню" in h.text() and len(h.transport.sends) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("language", ["ru", "en", "ar"])
def test_onboarding_localized_with_synthetic_url(language: str) -> None:
    copy = COPY[language]
    channel = ChannelOnboarding().channel_url
    for state in (
        None,
        Membership.NOT_MEMBER,
        Membership.PENDING,
        Membership.UNKNOWN,
        Membership.UNAVAILABLE,
    ):
        frame = render(View(Screen.MEMBERSHIP, membership=state), language, channel_url=channel)
        assert copy[f"membership_{state or 'checking'}"] in frame.text
        buttons = frame.keyboard.inline_keyboard
        assert buttons[0][0].text == copy["membership_join"] and buttons[0][0].url == channel
        assert [button.text for button in buttons[-1]] == [copy["help"], copy["back"]]
        if state is not None:
            assert buttons[1][0].text == copy["membership_check"]
    with pytest.raises(ValueError):
        ChannelOnboarding(enabled=True, channel_url="https://example.org/real-channel")


def test_enabled_fixture_defaults_to_unknown() -> None:
    async def scenario() -> None:
        h = Harness(
            onboarding=ChannelOnboarding(enabled=True),
            membership=MembershipFixtures({OWNER + 1: Membership.MEMBER}),
        )
        await h.start()
        assert COPY["ru"]["membership_unknown"] in h.text()
        await h.start(user(OWNER + 1))
        assert "Главное меню" in h.text(OWNER + 1)

    asyncio.run(scenario())


@pytest.mark.parametrize("resource", ["membership", "quote"])
@pytest.mark.parametrize("failure", ["unexpected", "cancelled", "timeout", "invalid"])
def test_fixture_read_failures_are_bounded_localized_and_retryable(
    resource: str, failure: str
) -> None:
    class FailingFixture:
        def __init__(self) -> None:
            self.attempts = 0
            self.stopped = asyncio.Event()
            self.release = asyncio.Event()
            self.finished = asyncio.Event()

        async def fail_once(self) -> bool:
            self.attempts += 1
            if self.attempts != 1:
                return False
            if failure == "unexpected":
                raise RuntimeError("internal fixture detail")
            if failure == "cancelled":
                raise asyncio.CancelledError
            if failure == "timeout":
                try:
                    await self.release.wait()
                except asyncio.CancelledError:
                    self.stopped.set()
                    await self.release.wait()
                finally:
                    self.finished.set()
            return True

        async def read_quote(self, selection: Selection) -> Quote:
            if await self.fail_once():
                return Quote(selection, price="x" * 81)
            return Quote(selection)

        async def read_membership(self, _user_id: int) -> Membership:
            if await self.fail_once():
                # A string with the same text is not a verified enum response.
                return "member"  # type: ignore[return-value]
            return Membership.MEMBER

    async def scenario() -> None:
        fixture = FailingFixture()
        if resource == "membership":
            h = Harness(
                onboarding=ChannelOnboarding(enabled=True),
                membership=fixture,
                timeout=0.02,
            )
            await h.start()
            assert COPY["ru"]["membership_unavailable"] in h.text()
            await h.press("Проверить подписку")
            assert "Главное меню" in h.text()
        else:
            h = Harness(fixture, timeout=0.02)
            await h.start_english()
            await h.terms()
            await h.press("180 days")
            await h.press("3")
            assert COPY["en"]["quote_failure"] in h.text()
            assert "x" * 81 not in h.text()
            await h.press("Retry quote")
            assert h.text().count("Not configured") == 2
        assert all("internal fixture detail" not in (edit.text or "") for edit in h.transport.edits)
        if failure == "timeout":
            await fixture.stopped.wait()
            # Even an adapter that delays cancellation must not delay the retry screen.
            edits = len(h.transport.edits)
            fixture.release.set()
            await fixture.finished.wait()
            assert len(h.transport.edits) == edits

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_departed_membership_read_is_cancelled_and_late_verification_is_ignored() -> None:
    class DelayedMembership:
        def __init__(self) -> None:
            self.started = asyncio.Event()
            self.cancelled = asyncio.Event()
            self.release = asyncio.Event()

        async def read_membership(self, _user_id: int) -> Membership:
            self.started.set()
            try:
                await self.release.wait()
            except asyncio.CancelledError:
                self.cancelled.set()
                await self.release.wait()
            return Membership.MEMBER

    async def scenario() -> None:
        source = DelayedMembership()
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=source)
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.start())
            await source.started.wait()
            assert COPY["ru"]["membership_checking"] in h.text()
            await h.press("Назад")
            await source.cancelled.wait()
            source.release.set()
        assert COPY["ru"]["membership_pause"] in h.text()
        assert len(h.transport.sends) == 1 and len(h.transport.edits) == 1
        await h.press("Вернуться к проверке подписки")
        assert "Главное меню" in h.text()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize(
    "capacity",
    [0, -1, True, 1.0, 1.5, "1", None, float("inf"), float("nan")],
    ids=["zero", "negative", "bool", "whole-float", "fraction", "str", "none", "inf", "nan"],
)
def test_session_capacity_requires_a_positive_integer(capacity: object) -> None:
    with pytest.raises(ValueError, match="Session capacity must be a positive integer"):
        BotNavigation(FakeTransport(), max_sessions=cast(int, capacity))


def test_invalid_updates_do_not_use_the_only_session_slot() -> None:
    async def scenario() -> None:
        h = Harness(max_sessions=1)
        stranger = user(OWNER + 1)
        group = Chat(id=-101, type="group")
        for incoming in (
            message(1, text="/start"),
            message(1, from_user=user().model_copy(update={"is_bot": True}), text="/start"),
            message(1, from_user=stranger, text="/start"),
            message(1, chat_id=-1, from_user=user(-1), text="/start"),
            message(1, from_user=user(), text="/start").model_copy(update={"chat": group}),
        ):
            await h.dispatcher.feed_update(h.bot, Update(update_id=next(h.ids), message=incoming))

        frame = render(View(), "ru", channel_url="")
        callback = CallbackQuery(
            id="synthetic",
            from_user=stranger,
            chat_instance="demo",
            data=next(iter(frame.choices)),
            message=message(99, stranger.id, text=frame.text, reply_markup=frame.keyboard),
        )
        await h.feed(callback)
        await h.feed(callback.model_copy(update={"from_user": user(OWNER + 2)}))
        assert [answer.text for answer in h.transport.answers] == [COPY["ru"]["stale"]] * 2
        assert not h.transport.sends and not h.transport.edits and not h.transport.lookups

        await h.start()
        assert [send.chat_id for send in h.transport.sends] == [OWNER]
        assert COPY["ru"]["home"] in h.text()

    asyncio.run(scenario())


def test_full_capacity_keeps_confirmed_navigation_and_onboarding_admission() -> None:
    async def scenario() -> None:
        source = MutableMembership(Membership.MEMBER)
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=source, max_sessions=2)
        await h.start_english()
        await h.start(user(OWNER + 1, language="ar"))
        assert COPY["ru"]["home"] in h.text(OWNER + 1)
        owner_message = h.current().message_id
        second_message = h.current(OWNER + 1).message_id
        owner_help = h.tap("Help")
        sends, edits = len(h.transport.sends), len(h.transport.edits)
        answers = len(h.transport.answers)
        source.state = Membership.NOT_MEMBER

        for actor in (user(OWNER + 2), user(OWNER + 2), user(OWNER + 3)):
            await h.start(actor)
        assert len(h.transport.sends) == sends == 2 and len(h.transport.edits) == edits
        assert set(h.transport.messages) == {OWNER, OWNER + 1}
        assert len(h.transport.answers) == answers and not h.transport.lookups
        assert source.reads == [OWNER, OWNER + 1]

        await h.feed(owner_help.model_copy(update={"from_user": user(OWNER + 2)}))
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        assert len(h.transport.edits) == edits
        await h.feed(owner_help)
        assert COPY["en"]["help_text"] in h.text()
        await h.feed(owner_help)
        assert h.transport.answers[-1].text == COPY["en"]["stale"]
        await h.start(user(language="ru"))
        await h.start(user(OWNER + 1, language="en"))
        assert COPY["en"]["home"] in h.text() and h.current().message_id == owner_message
        assert COPY["ru"]["home"] in h.text(OWNER + 1)
        assert h.current(OWNER + 1).message_id == second_message
        assert len(h.transport.sends) == 2 and source.reads == [OWNER, OWNER + 1]

    asyncio.run(scenario())


def test_concurrent_starts_reserve_the_last_slot_before_transport_confirmation() -> None:
    async def scenario() -> None:
        h = Harness(max_sessions=2)
        await h.start()
        winner = user(OWNER + 1)
        entered = asyncio.Event()
        release = asyncio.Event()

        async def pause(request: SendMessage) -> None:
            if request.chat_id == winner.id:
                entered.set()
                await release.wait()

        h.transport.before_send = pause
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.start(winner))
            await entered.wait()
            try:
                duplicate = tasks.create_task(h.start(winner))
                await asyncio.gather(h.start(user(OWNER + 2)), h.start(user(OWNER + 3)))
                assert not duplicate.done()
                assert [send.chat_id for send in h.transport.sends] == [OWNER, winner.id]
                assert set(h.transport.messages) == {OWNER}
                assert not h.transport.edits and not h.transport.lookups
            finally:
                release.set()

        assert set(h.transport.messages) == {OWNER, winner.id}
        assert [send.chat_id for send in h.transport.sends] == [OWNER, winner.id]
        assert [(edit.chat_id, edit.message_id) for edit in h.transport.edits] == [
            (winner.id, h.current(winner.id).message_id)
        ]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("path", ["initial", "replacement"])
def test_full_capacity_preserves_unconfirmed_send_for_explicit_recovery(path: str) -> None:
    async def lose_response(request: SendMessage) -> None:
        raise TelegramNetworkError(request, "synthetic response lost after applying send")

    async def scenario() -> None:
        h = Harness(max_sessions=1)
        if path == "initial":
            h.transport.after_send = lose_response
            await h.start()
            unconfirmed = h.tap("Мой профиль")
        else:
            await h.start()
            h.transport.deleted.add(h.current().message_id)
            h.transport.after_send = lose_response
            await h.press("Моя подписка")
            unconfirmed = h.tap("Настроить подписку")
        pending = h.transport.sends[-1]
        sent_count, edit_count = len(h.transport.sends), len(h.transport.edits)
        applied = h.current()

        await h.start(user(OWNER + 1))
        await h.feed(unconfirmed)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        assert not h.transport.lookups
        await h.start()
        assert h.transport.lookups == [pending] and h.transport.lookups[0] is pending
        assert len(h.transport.sends) == sent_count and len(h.transport.edits) == edit_count

        h.transport.send_resolutions[id(pending)] = applied
        await h.start()
        assert len(h.transport.lookups) == 2 and h.transport.lookups[-1] is pending
        assert h.transport.edits[-1].message_id == applied.message_id
        assert h.current().message_id == applied.message_id and COPY["ru"]["home"] in h.text()
        await h.feed(unconfirmed)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        await h.press("Помощь")
        assert COPY["ru"]["help_text"] in h.text() and len(h.transport.sends) == sent_count

    asyncio.run(scenario())


def test_full_capacity_does_not_bypass_an_admitted_chats_cooldown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    async def limit(request: EditMessageText) -> None:
        raise TelegramRetryAfter(request, "synthetic rate limit", retry_after=3)

    async def scenario() -> None:
        nonlocal now
        h = Harness(max_sessions=1)
        await h.start()
        original = h.current().message_id
        action = h.tap("Мой профиль")
        h.transport.before_edit = limit
        await h.feed(action)
        h.transport.before_edit = None

        now = 2_999_999_999
        await h.start(user(OWNER + 1))
        await h.start()
        await h.feed(action)
        assert len(h.transport.sends) == len(h.transport.edits) == 1
        assert COPY["ru"]["home"] in h.text() and not h.transport.lookups

        now = 3_000_000_000
        await h.start(user(OWNER + 1))
        await h.feed(action)
        assert COPY["ru"]["profile_text"] in h.text() and h.current().message_id == original
        assert len(h.transport.sends) == 1 and len(h.transport.edits) == 2
        assert not h.transport.lookups

    asyncio.run(scenario())


def test_full_capacity_keeps_pending_quote_read_and_frame() -> None:
    async def scenario() -> None:
        entered = asyncio.Event()
        release = asyncio.Event()

        class DelayedQuote:
            async def read_quote(self, selection: Selection, /) -> Quote:
                entered.set()
                await release.wait()
                return Quote(selection, price="synthetic quote")

        h = Harness(DelayedQuote(), max_sessions=1)
        await h.start_english()
        await h.terms()
        await h.press("90 days")
        async with asyncio.TaskGroup() as tasks:
            press = tasks.create_task(h.press("3"))
            await entered.wait()
            try:
                loading = h.current()
                edits = len(h.transport.edits)
                assert "Loading the quote" in h.text()
                await asyncio.gather(h.start(user(OWNER + 1)), h.start(user(OWNER + 2)))
                assert not press.done() and h.current() is loading
                assert len(h.transport.sends) == 1 and len(h.transport.edits) == edits
                assert not h.transport.lookups
            finally:
                release.set()

        assert "synthetic quote" in h.text() and "Devices: 3" in h.text()
        assert h.current().message_id == loading.message_id
        assert len(h.transport.edits) == edits + 1

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("setting", ["max_ack_tasks", "max_read_tasks"])
@pytest.mark.parametrize(
    "value",
    [0, -1, True, 1.0, "1", None, float("inf"), float("nan")],
    ids=["zero", "negative", "bool", "float", "str", "none", "inf", "nan"],
)
def test_ancillary_capacity_requires_positive_integers(setting: str, value: object) -> None:
    capacity = cast(int, value)
    with pytest.raises(ValueError, match=f"{setting} must be a positive integer"):
        BotNavigation(
            FakeTransport(),
            max_ack_tasks=capacity if setting == "max_ack_tasks" else 1,
            max_read_tasks=capacity if setting == "max_read_tasks" else 1,
        )


@pytest.mark.parametrize("interrupt", ["timeout", "caller_cancelled"])
def test_ack_capacity_retains_resistant_task_and_preserves_callback_authority(
    interrupt: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        h = Harness(max_ack_tasks=1)
        second = user(OWNER + 1)
        await h.start()
        await h.start(second)
        owner_action = h.tap("Мой профиль")
        second_action = h.tap("Моя подписка", actor=second)
        paused = PausedAttempt()
        expire = asyncio.Event()

        async def hold_first_ack(request: AnswerCallbackQuery) -> None:
            if request.callback_query_id == owner_action.id:
                await paused(request)
                if interrupt == "timeout":
                    raise RuntimeError("synthetic late acknowledgement error")

        async def controlled_ack_wait(task: asyncio.Task[None], timeout: float) -> None:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            await delivery.await_transport(task, timeout)

        h.transport.on_answer = hold_first_ack
        if interrupt == "timeout":
            monkeypatch.setattr(navigation, "await_transport", controlled_ack_wait)

        async with asyncio.TaskGroup() as tasks:
            owner = tasks.create_task(h.feed(owner_action))
            await paused.entered.wait()
            try:
                foreign = owner_action.model_copy(update={"from_user": user(OWNER + 2)})
                stale = second_action.model_copy(update={"data": "pv:stale"})
                await asyncio.gather(h.feed(foreign), h.feed(stale))
                assert len(h.transport.answers) == 1 and not h.transport.edits

                if interrupt == "timeout":
                    expire.set()
                    await owner
                    assert COPY["ru"]["profile_text"] in h.text()
                else:
                    owner.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await owner
                    assert COPY["ru"]["home"] in h.text()
                await paused.cancelled.wait()

                for _ in range(3):
                    await asyncio.gather(h.feed(foreign), h.feed(stale))
                await h.feed(second_action)
                assert COPY["ru"]["status"] in h.text(second.id)
                assert len(h.transport.answers) == 1 and len(h.transport.sends) == 2
                assert [edit.chat_id for edit in h.transport.edits].count(second.id) == 1
                h.transport.on_answer = None
            finally:
                paused.release.set()
        await paused.finished.wait()
        await asyncio.sleep(0)  # Run the task's completion callback.

        stale = second_action.model_copy(update={"data": "pv:stale"})
        await h.feed(stale)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        await h.feed(h.tap("Назад", actor=second))
        assert h.transport.answers[-1].text is None
        assert len(h.transport.answers) == 3 and COPY["ru"]["home"] in h.text(second.id)
        assert len(h.transport.sends) == 2 and not h.transport.lookups

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_read_capacity_is_shared_and_timeout_keeps_cancelling_quote_counted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        expire = asyncio.Event()
        reads: list[Selection] = []

        class DelayedQuote:
            async def read_quote(self, selection: Selection, /) -> Quote:
                reads.append(selection)
                if len(reads) == 1:
                    await paused(selection)
                    return Quote(selection, price="late fixture")
                return Quote(selection, price="current fixture")

        async def controlled_wait(
            tasks: tuple[asyncio.Task[Quote | Membership], ...], *, timeout: float
        ) -> tuple[set[asyncio.Task[Quote | Membership]], set[asyncio.Task[Quote | Membership]]]:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            return await asyncio.wait(tasks, timeout=timeout)

        monkeypatch.setattr(navigation, "wait", controlled_wait)
        membership = MutableMembership(Membership.MEMBER)
        h = Harness(
            DelayedQuote(),
            onboarding=ChannelOnboarding(enabled=True, existing_customers=frozenset({OWNER})),
            membership=membership,
            max_read_tasks=1,
        )
        await h.start_english()
        await h.terms()
        await h.press("90 days")
        second = user(OWNER + 1)
        async with asyncio.TaskGroup() as tasks:
            quote = tasks.create_task(h.press("3"))
            await paused.entered.wait()
            try:
                await h.start(second)
                assert COPY["ru"]["membership_unavailable"] in h.text(second.id)
                assert not membership.reads and not quote.done()

                expire.set()
                await quote
                await paused.cancelled.wait()
                for _ in range(3):
                    await h.feed(h.tap("Проверить подписку", actor=second))
                    await h.press("Retry quote")
                    assert COPY["ru"]["membership_unavailable"] in h.text(second.id)
                    assert COPY["en"]["quote_failure"] in h.text()
                    assert "Devices: 3" in h.text()
                assert not membership.reads and reads == [Selection(90, 3)]
                owner_frame, second_frame = h.current(), h.current(second.id)
            finally:
                paused.release.set()
        await paused.finished.wait()
        await asyncio.sleep(0)  # Run the task's completion callback.
        assert h.current() is owner_frame and h.current(second.id) is second_frame
        await h.feed(h.tap("Проверить подписку", actor=second))
        await h.press("Retry quote")
        assert COPY["ru"]["home"] in h.text(second.id) and membership.reads == [second.id]
        assert "current fixture" in h.text() and reads == [Selection(90, 3)] * 2
        assert all("late fixture" not in (edit.text or "") for edit in h.transport.edits)

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("interrupt", ["departed_frame", "caller_cancelled"])
def test_late_membership_cannot_admit_or_clear_newer_read(interrupt: str) -> None:
    loop_errors: list[object] = []

    async def scenario() -> None:
        asyncio.get_running_loop().set_exception_handler(
            lambda _loop, context: loop_errors.append(context["message"])
        )
        first, second = PausedAttempt(), PausedAttempt()
        reads: list[int] = []

        class DelayedMembership:
            async def read_membership(self, user_id: int, /) -> Membership:
                reads.append(user_id)
                if len(reads) == 1:
                    await first(user_id)
                    return Membership.MEMBER
                if len(reads) == 2:
                    await second(user_id)
                    raise RuntimeError("synthetic late membership error")
                return Membership.NOT_MEMBER

        h = Harness(
            onboarding=ChannelOnboarding(enabled=True),
            membership=DelayedMembership(),
            max_read_tasks=2,
        )
        stranger = user(OWNER + 1)
        async with asyncio.TaskGroup() as tasks:
            original = tasks.create_task(h.start())
            try:
                await first.entered.wait()
                if interrupt == "caller_cancelled":
                    original.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await original
                    await first.cancelled.wait()
                await h.press("Назад")
                await first.cancelled.wait()

                newer = tasks.create_task(h.press("Вернуться к проверке подписки"))
                await second.entered.wait()
                await h.start(stranger)
                assert COPY["ru"]["membership_unavailable"] in h.text(stranger.id)
                assert reads == [OWNER, OWNER]
                current = h.current()

                first.release.set()
                await first.finished.wait()
                await asyncio.sleep(0)  # Run the task's completion callback.
                if interrupt == "departed_frame":
                    await original
                assert h.current() is current and not newer.done()
                await h.press("Назад")
                await second.cancelled.wait()
                assert COPY["ru"]["membership_pause"] in h.text()
                newer.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await newer
            finally:
                first.release.set()
                second.release.set()
        await second.finished.wait()
        await asyncio.sleep(0)  # Run the task's completion callback.

        await h.start()
        assert COPY["ru"]["membership_not_member"] in h.text()
        assert reads == [OWNER] * 3 and len(h.transport.sends) == 2
        assert all(
            COPY["ru"]["home"] != (edit.text or "").split("\n\n")[-1] for edit in h.transport.edits
        )

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))
    assert not loop_errors


@pytest.mark.parametrize("setting", ["max_handlers", "max_handlers_per_session"])
@pytest.mark.parametrize(
    "value",
    [0, -1, True, 1.0, "1", None, float("inf"), float("nan")],
    ids=["zero", "negative", "bool", "float", "str", "none", "inf", "nan"],
)
def test_handler_limits_require_positive_integers(setting: str, value: object) -> None:
    limit = cast(int, value)
    with pytest.raises(ValueError, match=f"{setting} must be a positive integer"):
        BotNavigation(
            FakeTransport(),
            max_handlers=limit if setting == "max_handlers" else 1,
            max_handlers_per_session=limit if setting == "max_handlers_per_session" else 1,
        )


def test_session_handler_limit_bounds_lock_waiters_and_reuses_cancelled_slot() -> None:
    async def scenario() -> None:
        h = Harness(max_handlers=3, max_handlers_per_session=2)
        await h.start()
        home = h.current()
        profile = h.tap("Мой профиль")
        help_action = h.tap("Помощь")
        paused = PausedAttempt()

        async def pause_profile_ack(request: AnswerCallbackQuery) -> None:
            if request.callback_query_id == profile.id:
                await paused(request)

        async def enter_start(entered: asyncio.Event) -> None:
            entered.set()
            await h.navigation.start(message(1, from_user=user(), text="/start"))

        async def enter_callback(entered: asyncio.Event) -> None:
            entered.set()
            await h.navigation.callback(help_action)

        h.transport.on_answer = pause_profile_ack
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.feed(profile))
            await paused.entered.wait()
            try:
                entered = asyncio.Event()
                waiter = tasks.create_task(enter_start(entered))
                await entered.wait()
                assert not waiter.done()

                stale = help_action.model_copy(update={"data": "pv:stale"})
                for _ in range(3):
                    await asyncio.gather(h.start(), h.feed(help_action), h.feed(stale))
                assert h.current() is home and not h.transport.edits
                assert [answer.callback_query_id for answer in h.transport.answers] == [profile.id]

                stranger = user(OWNER + 1)
                await h.feed(help_action.model_copy(update={"from_user": stranger}))
                await h.start(stranger, chat_id=OWNER)
                assert h.transport.answers[-1].text == COPY["ru"]["stale"]
                assert OWNER + 1 not in h.transport.messages
                await h.start(stranger)
                assert COPY["ru"]["home"] in h.text(stranger.id)

                waiter.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await waiter
                entered = asyncio.Event()
                replacement = tasks.create_task(enter_callback(entered))
                await entered.wait()
                assert not replacement.done() and h.current() is home
            finally:
                paused.release.set()

        assert COPY["ru"]["profile_text"] in h.text()
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        assert [edit.message_id for edit in h.transport.edits] == [home.message_id]
        await h.press("Назад")
        assert COPY["ru"]["home"] in h.text() and h.current().message_id == home.message_id
        assert len(h.transport.sends) == 2 and not h.transport.lookups

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("path", ["start_membership", "callback_quote"])
def test_instance_handler_limit_covers_reads_and_rejects_before_session_creation(path: str) -> None:
    async def scenario() -> None:
        entered, release = asyncio.Event(), asyncio.Event()
        memberships: list[int] = []
        quotes: list[Selection] = []

        class DelayedFixtures:
            async def read_membership(self, user_id: int, /) -> Membership:
                memberships.append(user_id)
                if user_id == OWNER:
                    entered.set()
                    await release.wait()
                return Membership.MEMBER

            async def read_quote(self, selection: Selection, /) -> Quote:
                quotes.append(selection)
                entered.set()
                await release.wait()
                return Quote(selection, price="current fixture")

        fixtures = DelayedFixtures()
        existing = frozenset({OWNER}) if path == "callback_quote" else frozenset()
        h = Harness(
            fixtures,
            onboarding=ChannelOnboarding(enabled=True, existing_customers=existing),
            membership=fixtures,
            max_handlers=1,
            max_handlers_per_session=2,
            max_sessions=2,
        )
        if path == "callback_quote":
            await h.start_english()
            await h.terms()
            await h.press("90 days")

        async with asyncio.TaskGroup() as tasks:
            work = h.press("3") if path == "callback_quote" else h.start()
            active = tasks.create_task(work)
            await entered.wait()
            try:
                pending = h.current()
                action = h.tap("Change devices" if path == "callback_quote" else "Назад")
                sends, edits, answers = (
                    len(h.transport.sends),
                    len(h.transport.edits),
                    len(h.transport.answers),
                )
                for _ in range(3):
                    await asyncio.gather(h.start(user(OWNER + 1)), h.start(), h.feed(action))
                assert not active.done() and h.current() is pending
                assert len(h.transport.sends) == sends and len(h.transport.edits) == edits
                assert len(h.transport.answers) == answers and not h.transport.lookups
                assert memberships == ([] if path == "callback_quote" else [OWNER])
                assert quotes == ([Selection(90, 3)] if path == "callback_quote" else [])
            finally:
                release.set()

        if path == "callback_quote":
            assert "current fixture" in h.text() and "Devices: 3" in h.text()
        else:
            assert COPY["ru"]["home"] in h.text()
        await h.start(user(OWNER + 2))
        assert set(h.transport.messages) == {OWNER, OWNER + 2}
        assert COPY["ru"]["home"] in h.text(OWNER + 2)
        await h.start(user(language="ar"))
        assert COPY["en" if path == "callback_quote" else "ru"]["home"] in h.text()
        assert h.current().message_id == pending.message_id
        assert memberships == ([OWNER + 2] if path == "callback_quote" else [OWNER, OWNER + 2])

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("outcome", ["applied", "rate_limited"])
def test_handler_cancellation_releases_capacity_and_preserves_delivery(
    outcome: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    async def scenario() -> None:
        nonlocal now
        h = Harness(max_handlers=1, max_handlers_per_session=1)
        paused = PausedAttempt()

        async def interrupt_send(request: SendMessage) -> None:
            if request.chat_id == OWNER:
                await paused(request)
                if outcome == "rate_limited":
                    raise TelegramRetryAfter(request, "synthetic rate limit", retry_after=3)

        if outcome == "rate_limited":
            h.transport.before_send = interrupt_send
        else:
            h.transport.after_send = interrupt_send

        active = asyncio.create_task(h.start())
        try:
            await paused.entered.wait()
            other = user(OWNER + 1)
            await asyncio.gather(h.start(other), h.start())
            assert len(h.transport.sends) == 1 and not h.transport.lookups

            active.cancel()
            with pytest.raises(asyncio.CancelledError):
                await active
            await paused.cancelled.wait()
            await h.start(other)
            await h.start()
            assert [request.chat_id for request in h.transport.sends] == [OWNER, other.id]
            assert not h.transport.lookups and not h.transport.edits
            assert COPY["ru"]["home"] in h.text(other.id)
        finally:
            paused.release.set()
        await paused.finished.wait()

        pending = h.transport.sends[0]
        if outcome == "rate_limited":
            h.transport.before_send = None
            now = 2_999_999_999
            await h.start()
            assert len(h.transport.sends) == 2 and not h.transport.lookups
            now = 3_000_000_000
            await h.start()
            assert len(h.transport.sends) == 3 and not h.transport.lookups
        else:
            h.transport.after_send = None
            applied = h.transport.applied_sends[id(pending)]
            h.transport.send_resolutions[id(pending)] = applied
            await h.start()
            assert len(h.transport.sends) == 2 and len(h.transport.lookups) == 1
            assert (
                h.transport.lookups[0] is pending and h.current().message_id == applied.message_id
            )
        await h.press("Помощь")
        assert COPY["ru"]["help_text"] in h.text()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("path", ["start", "callback"])
def test_handler_slot_released_on_render_error(path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_render(_view: View, _language: str, *, channel_url: str) -> Frame:
        raise RuntimeError("synthetic render failure")

    async def scenario() -> None:
        h = Harness(max_handlers=1, max_handlers_per_session=1)
        await h.start()
        action = h.tap("Мой профиль")
        before = h.current()

        async def update() -> None:
            if path == "start":
                await h.start()
            else:
                await h.feed(action)

        with monkeypatch.context() as patch:
            patch.setattr(navigation, "render", broken_render)
            with pytest.raises(RuntimeError, match="synthetic render failure"):
                await update()
        assert h.current() is before and not h.transport.edits
        await update()
        assert len(h.transport.edits) == 1 and len(h.transport.sends) == 1
        expected = "home" if path == "start" else "profile_text"
        assert COPY["ru"][expected] in h.text() and h.current().message_id == before.message_id

    asyncio.run(scenario())


SNAPSHOT_AT = datetime(2032, 2, 18, 12, 45, tzinfo=UTC)
PERIOD = "fixture-period"
GIB = 1024**3
SUBSCRIPTION = SubscriptionSnapshot(
    OWNER,
    SNAPSHOT_AT,
    status=SubscriptionStatus.ACTIVE,
    period_id=PERIOD,
    expires_at=datetime(2032, 3, 19, 16, 5, tzinfo=UTC),
    quota_bytes=3 * GIB,
    usage=UsageMeasurement(PERIOD, SNAPSHOT_AT - timedelta(minutes=1), 3 * GIB // 2),
)


class SubscriptionFixture:
    def __init__(self, snapshot: SubscriptionSnapshot) -> None:
        self.snapshot = snapshot
        self.reads: list[int] = []

    async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
        self.reads.append(chat_id)
        return self.snapshot


async def subscription_menu(h: Harness, language: str) -> None:
    await h.start(user(language="ar"))
    if language != "ru":
        await h.open_languages()
        await h.press({"en": "English", "ar": "العربية"}[language])
        await h.press(COPY[language]["back"])


@pytest.mark.parametrize("language", ["ru", "en", "ar"])
def test_default_subscription_shows_unknown_without_claiming_usage(language: str) -> None:
    async def scenario() -> None:
        h = Harness()
        await subscription_menu(h, language)
        copy = COPY[language]
        original = h.current().message_id
        edits = len(h.transport.edits)
        await h.press(copy["subscription"])
        lines = h.text().splitlines()
        assert lines[0] == copy["demo"]
        assert f"{copy['status']}: {copy['subscription_unknown']}" in lines
        assert all(
            f"{copy[key]}: —" in lines
            for key in ("expiry", "traffic", "used_traffic", "remaining_traffic")
        )
        assert not any(copy["measured_at"] in line for line in lines)
        assert h.labels() == [
            [copy["configure"]],
            [copy["registered_devices"]],
            [copy["trial"]],
            [copy["back"]],
        ]
        assert len(h.transport.edits) == edits + 1 and len(h.transport.sends) == 1
        assert h.current().message_id == original

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("language", "expiry", "observed", "quota", "usage"),
    [
        ("ru", "19.03.2032 16:05 UTC", "18.02.2032 12:44 UTC", "3 GiB", "1,5 GiB"),
        ("en", "03/19/2032 16:05 UTC", "02/18/2032 12:44 UTC", "3 GiB", "1.5 GiB"),
        (
            "ar",
            "\u2066١٩/٠٣/٢٠٣٢ ١٦:٠٥ UTC\u2069",
            "\u2066١٨/٠٢/٢٠٣٢ ١٢:٤٤ UTC\u2069",
            "\u2066٣ GiB\u2069",
            "\u2066١٫٥ GiB\u2069",
        ),
    ],
)
def test_subscription_snapshot_is_localized_and_keeps_configure_back(
    language: str, expiry: str, observed: str, quota: str, usage: str
) -> None:
    async def scenario() -> None:
        source = SubscriptionFixture(SUBSCRIPTION)
        h = Harness(subscription=source)
        await subscription_menu(h, language)
        copy = COPY[language]
        original = h.current().message_id
        await h.press(copy["subscription"])
        assert h.text().split("\n\n") == [
            copy["demo"],
            copy["subscription"],
            "\n".join(
                (
                    f"{copy['status']}: {copy['subscription_active']}",
                    f"{copy['expiry']}: {expiry}",
                    f"{copy['traffic']}: {quota}",
                    f"{copy['used_traffic']}: {usage}",
                    f"{copy['remaining_traffic']}: {usage}",
                    f"{copy['measured_at']}: {observed} · {copy['measurement_fresh']}",
                )
            ),
        ]
        assert PERIOD not in h.text() and "https://" not in h.text()
        assert h.labels() == [
            [copy["configure"]],
            [copy["registered_devices"]],
            [copy["trial"]],
            [copy["back"]],
        ]
        await h.press(copy["configure"])
        assert copy["terms"] in h.text()
        await h.press(copy["back"])
        assert copy["subscription_active"] in h.text() and source.reads == [OWNER, OWNER]
        await h.press(copy["back"])
        assert h.text().endswith(copy["home"])
        assert len(h.transport.sends) == 1 and h.current().message_id == original
        assert all(edit.message_id == original for edit in h.transport.edits)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("status", "end", "quota_bytes", "used_bytes", "age_seconds", "values", "freshness"),
    [
        pytest.param(SubscriptionStatus.NONE, None, None, None, 0, None, None, id="none"),
        pytest.param(
            SubscriptionStatus.UNKNOWN, None, None, None, 0, ("—", "—", "—"), None, id="unknown"
        ),
        pytest.param(
            SubscriptionStatus.DEGRADED,
            None,
            1024,
            None,
            0,
            ("1 KiB", "—", "—"),
            None,
            id="known-quota-only",
        ),
        pytest.param(
            SubscriptionStatus.ACTIVE,
            None,
            1024,
            0,
            -30,
            ("1 KiB", "0 B", "1 KiB"),
            "measurement_fresh",
            id="verified-zero",
        ),
        pytest.param(
            SubscriptionStatus.ACTIVE,
            None,
            None,
            0,
            299,
            ("—", "0 B", "—"),
            "measurement_fresh",
            id="known-usage-only",
        ),
        pytest.param(
            SubscriptionStatus.HELD,
            None,
            1024,
            1023,
            299,
            ("1 KiB", "1023 B", "1 B"),
            "measurement_fresh",
            id="held",
        ),
        pytest.param(
            SubscriptionStatus.EXHAUSTED,
            None,
            1024,
            2048,
            300,
            ("1 KiB", "2 KiB", "0 B"),
            "measurement_stale",
            id="stale-over-limit",
        ),
        pytest.param(
            SubscriptionStatus.EXHAUSTED,
            None,
            0,
            None,
            0,
            ("0 B", "—", "—"),
            None,
            id="exhausted-missing-sample",
        ),
        pytest.param(
            SubscriptionStatus.EXPIRED,
            SNAPSHOT_AT,
            MAX_BYTES,
            MAX_BYTES - 1,
            301,
            ("8 EiB", "8 EiB", "1 B"),
            "measurement_stale",
            id="expired-exact-bytes",
        ),
    ],
)
def test_subscription_distinguishes_state_zero_and_missing_facts(
    status: SubscriptionStatus,
    end: datetime | None,
    quota_bytes: int | None,
    used_bytes: int | None,
    age_seconds: int,
    values: tuple[str, str, str] | None,
    freshness: str | None,
) -> None:
    async def scenario() -> None:
        usage = (
            UsageMeasurement(PERIOD, SNAPSHOT_AT - timedelta(seconds=age_seconds), used_bytes)
            if used_bytes is not None
            else None
        )
        period = PERIOD if any(fact is not None for fact in (end, quota_bytes, usage)) else None
        snapshot = SubscriptionSnapshot(OWNER, SNAPSHOT_AT, status, period, end, quota_bytes, usage)
        h = Harness(subscription=SubscriptionFixture(snapshot))
        await h.start()
        await h.press("Моя подписка")
        copy = COPY["ru"]
        lines = h.text().splitlines()
        assert f"{copy['status']}: {copy[f'subscription_{status}']}" in lines
        if values is None:
            assert not any(copy["expiry"] in line or copy["traffic"] in line for line in lines)
        else:
            for label, value in zip(
                ("traffic", "used_traffic", "remaining_traffic"), values, strict=True
            ):
                assert f"{copy[label]}: {value}" in lines
        observed = [line for line in lines if line.startswith(copy["measured_at"])]
        if freshness is not None:
            assert len(observed) == 1 and observed[0].endswith(copy[freshness])
        else:
            assert not observed
        assert copy["subscription_retry"] not in {button for row in h.labels() for button in row}

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "invalid",
    [
        pytest.param(object(), id="wrong-type"),
        pytest.param(replace(SUBSCRIPTION, chat_id=OWNER + 1), id="wrong-chat"),
        pytest.param(
            replace(SUBSCRIPTION, status=cast(SubscriptionStatus, "active")), id="raw-state"
        ),
        pytest.param(replace(SUBSCRIPTION, status=SubscriptionStatus.NONE), id="none-with-period"),
        pytest.param(replace(SUBSCRIPTION, period_id=None), id="missing-period"),
        pytest.param(replace(SUBSCRIPTION, quota_bytes=True), id="bool-bytes"),
        pytest.param(replace(SUBSCRIPTION, quota_bytes=MAX_BYTES + 1), id="overflow"),
        pytest.param(
            replace(SUBSCRIPTION, as_of=SNAPSHOT_AT.replace(tzinfo=None)), id="naive-clock"
        ),
        pytest.param(replace(SUBSCRIPTION, expires_at=SNAPSHOT_AT), id="active-at-expiry"),
        pytest.param(replace(SUBSCRIPTION, status=SubscriptionStatus.EXPIRED), id="expires-later"),
        pytest.param(
            replace(SUBSCRIPTION, status=SubscriptionStatus.EXHAUSTED), id="exhausted-below-cap"
        ),
        pytest.param(replace(SUBSCRIPTION, quota_bytes=GIB), id="active-over-cap"),
        pytest.param(
            replace(SUBSCRIPTION, usage=UsageMeasurement("old-period", SNAPSHOT_AT, 0)),
            id="wrong-period",
        ),
        pytest.param(
            replace(SUBSCRIPTION, usage=UsageMeasurement(PERIOD, SNAPSHOT_AT, -1)),
            id="negative-usage",
        ),
        pytest.param(
            replace(
                SUBSCRIPTION,
                usage=UsageMeasurement(
                    PERIOD, SNAPSHOT_AT + timedelta(seconds=30, microseconds=1), 0
                ),
            ),
            id="future-skew",
        ),
        pytest.param(
            replace(
                SUBSCRIPTION,
                expires_at=SNAPSHOT_AT + timedelta(seconds=1),
                usage=UsageMeasurement(PERIOD, SNAPSHOT_AT + timedelta(seconds=1), 0),
            ),
            id="observation-at-expiry",
        ),
    ],
)
def test_invalid_subscription_fails_closed_and_allows_retry(invalid: object) -> None:
    async def scenario() -> None:
        source = SubscriptionFixture(cast(SubscriptionSnapshot, invalid))
        h = Harness(subscription=source)
        await h.start()
        await h.press("Моя подписка")
        copy = COPY["ru"]
        assert h.text().endswith(copy["subscription_failure"])
        assert copy["subscription_active"] not in h.text() and PERIOD not in h.text()
        assert h.labels() == [
            [copy["subscription_retry"]],
            [copy["configure"]],
            [copy["registered_devices"]],
            [copy["trial"]],
            [copy["back"]],
        ]
        source.snapshot = SUBSCRIPTION
        await h.press(copy["subscription_retry"])
        assert f"{copy['status']}: {copy['subscription_active']}" in h.text()
        assert source.reads == [OWNER, OWNER] and len(h.transport.sends) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("error", [ValueError, asyncio.CancelledError])
def test_subscription_source_failure_is_localized_and_releases_read_slot(
    error: type[BaseException],
) -> None:
    class FailingSource(SubscriptionFixture):
        async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
            if not self.reads:
                self.reads.append(chat_id)
                raise error("synthetic adapter details")
            return await super().read_subscription(chat_id)

    async def scenario() -> None:
        source = FailingSource(SUBSCRIPTION)
        h = Harness(subscription=source, max_read_tasks=1, max_handlers=1)
        await subscription_menu(h, "ar")
        copy = COPY["ar"]
        await h.press(copy["subscription"])
        assert h.text().endswith(copy["subscription_failure"])
        assert all(
            "synthetic adapter details" not in (edit.text or "") for edit in h.transport.edits
        )
        await h.press(copy["subscription_retry"])
        assert f"{copy['status']}: {copy['subscription_active']}" in h.text()
        assert source.reads == [OWNER, OWNER]

    asyncio.run(scenario())


def test_subscription_read_shares_quote_capacity() -> None:
    async def scenario() -> None:
        entered, release = asyncio.Event(), asyncio.Event()
        other = user(OWNER + 1)

        class PendingQuote:
            async def read_quote(self, selection: Selection, /) -> Quote:
                entered.set()
                await release.wait()
                return Quote(selection)

        class ByChat(SubscriptionFixture):
            async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
                return replace(await super().read_subscription(chat_id), chat_id=chat_id)

        source = ByChat(SUBSCRIPTION)
        h = Harness(PendingQuote(), subscription=source, max_read_tasks=1)
        await h.start()
        await h.start(other)
        await h.press("Моя подписка")
        await h.press("Настроить подписку")
        await h.press("90 дней")
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press("3"))
            await entered.wait()
            try:
                await h.feed(h.tap("Моя подписка", actor=other))
                assert h.text(other.id).endswith(COPY["ru"]["subscription_failure"])
                assert COPY["ru"]["loading"] in h.text()
                assert source.reads == [OWNER]
            finally:
                release.set()
        await h.feed(h.tap(COPY["ru"]["subscription_retry"], actor=other))
        assert COPY["ru"]["subscription_active"] in h.text(other.id)
        assert source.reads == [OWNER, other.id]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_subscription_read_holds_navigation_handler_slot() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()

        class PendingSubscription(SubscriptionFixture):
            async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
                snapshot = await super().read_subscription(chat_id)
                await paused(snapshot)
                return snapshot

        source = PendingSubscription(SUBSCRIPTION)
        h = Harness(subscription=source, max_handlers=1, max_sessions=2)
        await h.start()
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press("Моя подписка"))
            await paused.entered.wait()
            try:
                loading = h.current()
                answers, edits = len(h.transport.answers), len(h.transport.edits)
                for _ in range(2):
                    await asyncio.gather(h.start(user(OWNER + 1)), h.press("Назад"))
                assert h.current() is loading and source.reads == [OWNER]
                assert len(h.transport.answers) == answers and len(h.transport.edits) == edits
                assert len(h.transport.sends) == 1
            finally:
                paused.release.set()
        assert COPY["ru"]["subscription_active"] in h.text()
        await h.start(user(OWNER + 2))
        assert set(h.transport.messages) == {OWNER, OWNER + 2}

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("interruption", ["navigate", "cancel", "timeout"])
def test_late_subscription_cannot_replace_a_newer_frame(
    interruption: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        expire = asyncio.Event()

        class PendingSubscription(SubscriptionFixture):
            async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
                first = not self.reads
                snapshot = await super().read_subscription(chat_id)
                if first:
                    await paused(snapshot)
                    return snapshot
                return SubscriptionSnapshot(chat_id, SNAPSHOT_AT, SubscriptionStatus.NONE)

        async def controlled_wait(
            tasks: tuple[asyncio.Task[navigation.FixtureResult], ...],
            *,
            timeout: float,
        ) -> tuple[
            set[asyncio.Task[navigation.FixtureResult]], set[asyncio.Task[navigation.FixtureResult]]
        ]:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            return await asyncio.wait(tasks, timeout=timeout)

        if interruption == "timeout":
            monkeypatch.setattr(navigation, "wait", controlled_wait)

        source = PendingSubscription(SUBSCRIPTION)
        h = Harness(subscription=source, max_read_tasks=2)
        await h.start()
        copy = COPY["ru"]
        async with asyncio.TaskGroup() as tasks:
            first = tasks.create_task(h.press(copy["subscription"]))
            await paused.entered.wait()
            try:
                assert h.text().endswith(copy["subscription_loading"])
                if interruption == "timeout":
                    expire.set()
                    await first
                    assert h.text().endswith(copy["subscription_failure"])
                    reopen = copy["subscription_retry"]
                else:
                    if interruption == "cancel":
                        first.cancel()
                        with pytest.raises(asyncio.CancelledError):
                            await first
                    await h.press(copy["back"])
                    reopen = copy["subscription"]
                await paused.cancelled.wait()
                await h.press(reopen)
                assert copy["subscription_none"] in h.text()
                assert source.reads == [OWNER, OWNER]
                current = h.current()
                edits = len(h.transport.edits)
            finally:
                paused.release.set()
        await paused.finished.wait()
        assert h.current() is current and len(h.transport.edits) == edits
        assert all(
            copy["subscription_active"] not in (edit.text or "") for edit in h.transport.edits
        )

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_subscription_requires_owned_current_callback_and_confirmed_loading_frame() -> None:
    async def deny_edit(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic unconfirmed edit")

    async def scenario() -> None:
        source = SubscriptionFixture(SUBSCRIPTION)
        h = Harness(subscription=source)
        await h.start()
        original = h.current().message_id
        action = h.tap("Моя подписка")
        await h.feed(action.model_copy(update={"from_user": user(OWNER + 1)}))
        await h.feed(action.model_copy(update={"message": message(99)}))
        assert not source.reads and not h.transport.edits
        assert [a.text for a in h.transport.answers] == [COPY["ru"]["stale"]] * 2

        h.transport.before_edit = deny_edit
        await h.feed(action)
        await h.feed(action)
        assert not source.reads and len(h.transport.edits) == 1
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        h.transport.before_edit = None
        await h.start()
        await h.feed(action)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"] and not source.reads
        await h.press("Моя подписка")
        assert COPY["ru"]["subscription_active"] in h.text() and source.reads == [OWNER]
        assert h.current().message_id == original and len(h.transport.sends) == 1

    asyncio.run(scenario())


DEVICE_INVENTORY = DeviceInventory(
    PERIOD,
    (
        RegisteredDevice(8, DevicePlatform.ANDROID, SNAPSHOT_AT - timedelta(days=1)),
        RegisteredDevice(3, DevicePlatform.IOS),
    ),
    reserved_slots=1,
    observed_at=SNAPSHOT_AT - timedelta(minutes=1),
)
DEVICE_SNAPSHOT = DeviceSnapshot(OWNER, SNAPSHOT_AT, PERIOD, 4, DEVICE_INVENTORY)


class DeviceFixture:
    def __init__(self, snapshot: DeviceSnapshot = DEVICE_SNAPSHOT) -> None:
        self.snapshot = snapshot
        self.reads: list[int] = []

    async def read_devices(self, chat_id: int, /) -> DeviceSnapshot:
        self.reads.append(chat_id)
        return self.snapshot


@pytest.mark.parametrize(
    ("language", "counts", "first", "second", "registered"),
    [
        ("ru", "431", "Устройство 1 · Android", "Устройство 2 · iOS", "17.02.2032 12:45 UTC"),
        ("en", "431", "Device 1 · Android", "Device 2 · iOS", "02/17/2032 12:45 UTC"),
        (
            "ar",
            "٤٣١",
            "الجهاز ١ · \u2066Android\u2069",
            "الجهاز ٢ · \u2066iOS\u2069",
            "\u2066١٧/٠٢/٢٠٣٢ ١٢:٤٥ UTC\u2069",
        ),
    ],
)
def test_registered_devices_localize_entries_slots_and_dates(
    language: str,
    counts: str,
    first: str,
    second: str,
    registered: str,
) -> None:
    async def scenario() -> None:
        source = DeviceFixture()
        h = Harness(subscription=SubscriptionFixture(SUBSCRIPTION), devices=source)
        await subscription_menu(h, language)
        copy = COPY[language]
        message_id = h.current().message_id
        await h.press(copy["subscription"])
        await h.press(copy["registered_devices"])
        lines = h.text().splitlines()
        assert lines[0] == copy["demo"] and copy["registered_devices"] in lines
        for key, amount in zip(
            ("device_capacity", "device_occupied", "device_available"), counts, strict=True
        ):
            assert f"{copy[key]}: {amount}" in lines
        assert f"{first} · {copy['device_registered_at']}: {registered}" in lines
        assert second in lines and copy["measurement_fresh"] in h.text()
        assert PERIOD not in h.text() and "https://" not in h.text()
        assert h.labels() == [[copy["back"]]] and source.reads == [OWNER]
        await h.press(copy["back"])
        assert copy["subscription_active"] in h.text()
        await h.press(copy["configure"])
        term = {"ru": "90 дней", "en": "90 days", "ar": "٩٠ يومًا"}[language]
        await h.press(term)
        assert copy["devices"] in h.text() and copy["registered_devices"] not in h.text()
        assert sum(len(row) for row in h.labels()[:2]) == 10
        assert len(h.transport.sends) == 1 and h.current().message_id == message_id
        assert all(
            edit.message_id == message_id and edit.parse_mode is None for edit in h.transport.edits
        )

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("snapshot", "slots", "note"),
    [
        pytest.param(None, ("—", "—", "—"), "devices_unknown", id="unconfigured"),
        pytest.param(
            DeviceSnapshot(OWNER, SNAPSHOT_AT), ("—", "—", "—"), "devices_unknown", id="unknown"
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, inventory=None),
            ("4", "—", "—"),
            "devices_unknown",
            id="capacity-only",
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, capacity=1, inventory=DeviceInventory(PERIOD, (), 0)),
            ("1", "0", "1"),
            "devices_empty",
            id="confirmed-empty",
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, inventory=DeviceInventory(PERIOD, ())),
            ("4", "—", "—"),
            "devices_empty",
            id="unknown-reservations",
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, capacity=None),
            ("—", "3", "—"),
            "measurement_fresh",
            id="unknown-capacity",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                capacity=3,
                inventory=replace(DEVICE_INVENTORY, observed_at=SNAPSHOT_AT - timedelta(minutes=5)),
            ),
            ("3", "3", "0"),
            "measurement_stale",
            id="stale-full",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                capacity=10,
                inventory=DeviceInventory(
                    PERIOD,
                    tuple(RegisteredDevice(i, DevicePlatform.UNKNOWN) for i in range(1, 11)),
                    0,
                ),
            ),
            ("10", "10", "0"),
            "device_platform_unknown",
            id="ten-entries",
        ),
    ],
)
def test_registered_devices_distinguish_known_counts_from_missing(
    snapshot: DeviceSnapshot | None,
    slots: tuple[str, str, str],
    note: str,
) -> None:
    async def scenario() -> None:
        h = Harness(devices=DeviceFixture(snapshot) if snapshot is not None else None)
        await h.start()
        copy = COPY["ru"]
        await h.press(copy["subscription"])
        await h.press(copy["registered_devices"])
        lines = h.text().splitlines()
        for key, amount in zip(
            ("device_capacity", "device_occupied", "device_available"), slots, strict=True
        ):
            assert f"{copy[key]}: {amount}" in lines
        assert copy[note] in h.text() and h.labels() == [[copy["back"]]]
        inventory = snapshot.inventory if snapshot is not None else None
        rows = [line for line in lines if line.startswith("Устройство ")]
        assert len(rows) == (len(inventory.entries) if inventory is not None else 0)
        if note == "measurement_stale":
            assert f"{copy['measured_at']}: 18.02.2032 12:40 UTC" in h.text()
        if inventory is not None and inventory.observed_at is None:
            assert copy["measurement_unknown"] in lines

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "snapshot",
    [
        pytest.param(replace(DEVICE_SNAPSHOT, chat_id=OWNER + 1), id="wrong-chat"),
        pytest.param(replace(DEVICE_SNAPSHOT, period_id=None), id="unbound-facts"),
        pytest.param(replace(DEVICE_SNAPSHOT, period_id="x" * 65), id="oversized-period"),
        pytest.param(replace(DEVICE_SNAPSHOT, period_id=" "), id="blank-period"),
        pytest.param(
            replace(DEVICE_SNAPSHOT, as_of=SNAPSHOT_AT.replace(tzinfo=None)), id="naive-snapshot"
        ),
        pytest.param(replace(DEVICE_SNAPSHOT, capacity=False), id="bool-capacity"),
        pytest.param(replace(DEVICE_SNAPSHOT, capacity=0), id="zero-capacity"),
        pytest.param(replace(DEVICE_SNAPSHOT, capacity=11), id="high-capacity"),
        pytest.param(
            replace(DEVICE_SNAPSHOT, capacity=2), id="registrations-and-reservations-over-cap"
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, inventory=replace(DEVICE_INVENTORY, period_id="foreign")),
            id="wrong-inventory-period",
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, inventory=replace(DEVICE_INVENTORY, reserved_slots=9)),
            id="over-hard-limit",
        ),
        pytest.param(
            replace(DEVICE_SNAPSHOT, inventory=replace(DEVICE_INVENTORY, reserved_slots=-1)),
            id="negative-reservations",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(
                    DEVICE_INVENTORY,
                    observed_at=SNAPSHOT_AT + timedelta(seconds=30, microseconds=1),
                ),
            ),
            id="future-skew",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(DEVICE_INVENTORY, entries=DEVICE_INVENTORY.entries[:1] * 2),
            ),
            id="duplicate",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(DEVICE_INVENTORY, entries=DEVICE_INVENTORY.entries[:1] * 11),
            ),
            id="oversized-list",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(
                    DEVICE_INVENTORY, entries=(RegisteredDevice(0, DevicePlatform.IOS),)
                ),
            ),
            id="invalid-id",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(
                    DEVICE_INVENTORY,
                    entries=(RegisteredDevice(1, cast(DevicePlatform, "<em>Android</em>")),),
                ),
            ),
            id="raw-platform",
        ),
        pytest.param(
            replace(
                DEVICE_SNAPSHOT,
                inventory=replace(
                    DEVICE_INVENTORY,
                    entries=(RegisteredDevice(1, DevicePlatform.IOS, SNAPSHOT_AT),),
                ),
            ),
            id="registered-after-observation",
        ),
    ],
)
def test_registered_devices_reject_inconsistent_fixture_facts(snapshot: DeviceSnapshot) -> None:
    assert not valid_devices(snapshot, OWNER, None)


@pytest.mark.parametrize("problem", ["adapter", "wrong-type", "old-period"])
def test_registered_devices_retry_keeps_subscription_binding(problem: str) -> None:
    class Unreliable(DeviceFixture):
        async def read_devices(self, chat_id: int, /) -> DeviceSnapshot:
            snapshot = await super().read_devices(chat_id)
            if len(self.reads) < 3:
                if problem == "adapter":
                    raise RuntimeError("synthetic source details")
                if problem == "wrong-type":
                    return cast(DeviceSnapshot, object())
                return replace(
                    snapshot,
                    period_id="fixture-old-period",
                    inventory=replace(DEVICE_INVENTORY, period_id="fixture-old-period"),
                )
            return snapshot

    async def scenario() -> None:
        source = Unreliable()
        h = Harness(
            subscription=SubscriptionFixture(SUBSCRIPTION), devices=source, max_read_tasks=1
        )
        await subscription_menu(h, "ar")
        copy = COPY["ar"]
        await h.press(copy["subscription"])
        await h.press(copy["registered_devices"])
        for _ in range(2):
            assert h.text().endswith(copy["devices_unavailable"])
            assert h.labels() == [[copy["devices_retry"]], [copy["back"]]]
            assert (
                "fixture-old-period" not in h.text() and "synthetic source details" not in h.text()
            )
            await h.press(copy["devices_retry"])
        assert "Android" in h.text() and source.reads == [OWNER] * 3
        assert len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_registered_devices_require_owned_confirmed_frame_and_keep_onboarding() -> None:
    async def deny_edit(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic unconfirmed edit")

    async def scenario() -> None:
        membership = MutableMembership(Membership.MEMBER)
        source = DeviceFixture()
        h = Harness(
            onboarding=ChannelOnboarding(enabled=True), membership=membership, devices=source
        )
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        action = h.tap(copy["registered_devices"])
        original = h.current().message_id
        edits = len(h.transport.edits)
        await h.feed(action.model_copy(update={"from_user": user(OWNER + 1)}))
        await h.feed(action.model_copy(update={"message": message(99)}))
        assert not source.reads and len(h.transport.edits) == edits
        assert [a.text for a in h.transport.answers[-2:]] == [copy["stale"]] * 2

        h.transport.before_edit = deny_edit
        await h.feed(action)
        await h.feed(action)
        assert not source.reads and len(h.transport.edits) == edits + 1
        assert h.transport.answers[-1].text == copy["stale"]
        h.transport.before_edit = None
        membership.state = Membership.NOT_MEMBER
        await h.start()
        await h.feed(action)
        assert not source.reads and h.transport.answers[-1].text == copy["stale"]
        await h.press(copy["subscription"])
        await h.press(copy["registered_devices"])
        assert "Android" in h.text() and source.reads == [OWNER]
        assert membership.reads == [OWNER]
        assert h.current().message_id == original and len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_registered_devices_share_read_capacity_with_subscription() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        other = user(OWNER + 1)

        class PendingSubscription(SubscriptionFixture):
            async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot:
                snapshot = replace(await super().read_subscription(chat_id), chat_id=chat_id)
                if chat_id == OWNER:
                    await paused(snapshot)
                return snapshot

        devices = DeviceFixture(replace(DEVICE_SNAPSHOT, chat_id=other.id))
        h = Harness(
            subscription=PendingSubscription(SUBSCRIPTION), devices=devices, max_read_tasks=1
        )
        copy = COPY["ru"]
        await h.start()
        await h.start(other)
        await h.feed(h.tap(copy["subscription"], actor=other))
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press(copy["subscription"]))
            await paused.entered.wait()
            try:
                await h.feed(h.tap(copy["registered_devices"], actor=other))
                for _ in range(2):
                    assert h.text(other.id).endswith(copy["devices_unavailable"])
                    await h.feed(h.tap(copy["devices_retry"], actor=other))
                assert h.text().endswith(copy["subscription_loading"]) and not devices.reads
            finally:
                paused.release.set()
        await h.feed(h.tap(copy["devices_retry"], actor=other))
        assert "Android" in h.text(other.id) and devices.reads == [other.id]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_registered_devices_read_holds_handler_slot() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()

        class PendingDevices(DeviceFixture):
            async def read_devices(self, chat_id: int, /) -> DeviceSnapshot:
                snapshot = await super().read_devices(chat_id)
                await paused(snapshot)
                return snapshot

        source = PendingDevices()
        h = Harness(devices=source, max_handlers=1, max_sessions=2)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press(copy["registered_devices"]))
            await paused.entered.wait()
            try:
                loading = h.current()
                acks, edits = len(h.transport.answers), len(h.transport.edits)
                await asyncio.gather(h.start(user(OWNER + 1)), h.press(copy["back"]))
                assert h.current() is loading and source.reads == [OWNER]
                assert len(h.transport.answers) == acks and len(h.transport.edits) == edits
                assert len(h.transport.sends) == 1
            finally:
                paused.release.set()
        assert "Android" in h.text()
        await h.start(user(OWNER + 2))
        assert set(h.transport.messages) == {OWNER, OWNER + 2}

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_explicit_no_subscription_does_not_offer_device_inventory() -> None:
    async def scenario() -> None:
        subscription = SubscriptionFixture(
            SubscriptionSnapshot(OWNER, SNAPSHOT_AT, SubscriptionStatus.NONE)
        )
        source = DeviceFixture()
        h = Harness(subscription=subscription, devices=source)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        assert copy["subscription_none"] in h.text()
        assert (
            h.labels() == [[copy["configure"]], [copy["trial"]], [copy["back"]]]
            and not source.reads
        )

    asyncio.run(scenario())


@pytest.mark.parametrize("interruption", ["back", "cancel", "timeout"])
def test_late_registered_devices_cannot_replace_newer_frame(
    interruption: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        expire = asyncio.Event()

        class PendingDevices(DeviceFixture):
            async def read_devices(self, chat_id: int, /) -> DeviceSnapshot:
                snapshot = await super().read_devices(chat_id)
                if len(self.reads) == 1:
                    await paused(snapshot)
                    return snapshot
                return replace(snapshot, inventory=DeviceInventory(PERIOD, (), 0))

        async def controlled_wait(
            tasks: tuple[asyncio.Task[navigation.FixtureResult], ...],
            *,
            timeout: float,
        ) -> tuple[
            set[asyncio.Task[navigation.FixtureResult]], set[asyncio.Task[navigation.FixtureResult]]
        ]:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            return await asyncio.wait(tasks, timeout=timeout)

        if interruption == "timeout":
            monkeypatch.setattr(navigation, "wait", controlled_wait)

        source = PendingDevices()
        h = Harness(devices=source, max_handlers=2, max_read_tasks=1)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        async with asyncio.TaskGroup() as tasks:
            read = tasks.create_task(h.press(copy["registered_devices"]))
            await paused.entered.wait()
            try:
                assert h.text().endswith(copy["devices_loading"])
                if interruption == "timeout":
                    expire.set()
                    await read
                    retry = copy["devices_retry"]
                else:
                    if interruption == "cancel":
                        read.cancel()
                        with pytest.raises(asyncio.CancelledError):
                            await read
                    await h.press(copy["back"])
                    assert copy["subscription_unknown"] in h.text()
                    retry = copy["registered_devices"]
                await paused.cancelled.wait()
                await h.press(retry)
                assert h.text().endswith(copy["devices_unavailable"]) and source.reads == [OWNER]
                unavailable = h.current()
            finally:
                paused.release.set()
        await paused.finished.wait()
        await asyncio.sleep(0)  # Allow the completed task to release its slot.
        assert h.current() is unavailable
        assert all("Android" not in (edit.text or "") for edit in h.transport.edits)
        await h.press(copy["devices_retry"])
        assert copy["devices_empty"] in h.text() and source.reads == [OWNER, OWNER]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


PAYMENT_DATE = SNAPSHOT_AT - timedelta(days=1)
SAMPLE_PAYMENT = PaymentRecord(
    "fixture-private-payment",
    PAYMENT_DATE,
    PaymentStatus.PAID,
    SampleAmount(1234, SampleCurrency.USD, 2),
)
PAYMENT_HISTORY = PaymentHistory(
    OWNER,
    SNAPSHOT_AT,
    (
        PaymentRecord(
            "fixture-private-older", PAYMENT_DATE - timedelta(days=1), PaymentStatus.FAILED
        ),
        SAMPLE_PAYMENT,
    ),
)


class PaymentFixture:
    def __init__(self, history: PaymentHistory = PAYMENT_HISTORY) -> None:
        self.history = history
        self.reads: list[int] = []

    async def read_payment_history(self, chat_id: int, /) -> PaymentHistory:
        self.reads.append(chat_id)
        return self.history


@pytest.mark.parametrize(
    ("language", "date", "amount", "paid"),
    [
        ("ru", "17.02.2032 12:45 UTC", "12,34 USD", "Оплачен"),
        ("en", "02/17/2032 12:45 UTC", "12.34 USD", "Paid"),
        ("ar", "\u2066١٧/٠٢/٢٠٣٢ ١٢:٤٥ UTC\u2069", "\u2066١٢٫٣٤ USD\u2069", "مدفوع"),
    ],
)
def test_payment_history_localizes_records_and_returns_to_profile(
    language: str,
    date: str,
    amount: str,
    paid: str,
) -> None:
    async def scenario() -> None:
        source = PaymentFixture()
        h = Harness(payments=source)
        await subscription_menu(h, language)
        copy = COPY[language]
        message_id = h.current().message_id
        await h.press(copy["profile"])
        action = h.tap(copy["payment_history"])
        await h.feed(action)
        blocks = h.text().split("\n\n")
        assert blocks[:2] == [copy["demo"], copy["payment_history"]]
        assert (
            blocks[2] == f"{date} · {paid}\n{copy['payment_sample_amount'].format(amount=amount)}"
        )
        assert blocks[3].endswith(f"{copy['payment_failed']}\n{copy['payment_amount_unknown']}")
        assert "fixture-private" not in h.text() and "https://" not in h.text()
        assert h.labels() == [[copy["back"]]] and source.reads == [OWNER]
        await h.feed(action)
        assert h.transport.answers[-1].text == copy["stale"] and source.reads == [OWNER]
        await h.press(copy["back"])
        assert copy["profile_text"] in h.text()
        assert h.labels() == [
            [copy["interface_language"]],
            [copy["payment_history"]],
            [copy["notifications"]],
            [copy["back"]],
        ]
        assert h.current().message_id == message_id and len(h.transport.sends) == 1
        assert all(
            edit.message_id == message_id and edit.parse_mode is None for edit in h.transport.edits
        )

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("history", "state"),
    [
        pytest.param(None, "payments_unknown", id="unconfigured"),
        pytest.param(PaymentHistory(OWNER, SNAPSHOT_AT), "payments_unknown", id="unknown"),
        pytest.param(
            PaymentHistory(OWNER, SNAPSHOT_AT, ()), "payments_empty", id="confirmed-empty"
        ),
    ],
)
def test_payment_history_distinguishes_empty_and_unknown(
    history: PaymentHistory | None, state: str
) -> None:
    async def scenario() -> None:
        h = Harness(payments=PaymentFixture(history) if history is not None else None)
        await h.start(user(language="en"))
        await h.press("Мой профиль")
        await h.press("История платежей")
        copy = COPY["ru"]
        assert h.text().split("\n\n") == [copy["demo"], copy["payment_history"], copy[state]]
        assert h.labels() == [[copy["back"]]]

    asyncio.run(scenario())


@pytest.mark.parametrize("language", ["ru", "en", "ar"])
def test_payment_history_renders_all_statuses_and_bounds_full_message(language: str) -> None:
    amounts = (
        SampleAmount(MAX_MINOR_UNITS, SampleCurrency.RUB, 2),
        SampleAmount(0, SampleCurrency.JPY, 0),
        SampleAmount(0, SampleCurrency.EUR, 2),
    )

    async def scenario() -> None:
        statuses = tuple(PaymentStatus)
        records = tuple(
            PaymentRecord(
                f"fixture-{index}",
                PAYMENT_DATE,
                statuses[index % len(statuses)],
                amounts[index % len(amounts)],
            )
            for index in range(MAX_PAYMENT_RECORDS)
        )
        h = Harness(payments=PaymentFixture(PaymentHistory(OWNER, SNAPSHOT_AT, records)))
        await subscription_menu(h, language)
        copy = COPY[language]
        await h.press(copy["profile"])
        await h.press(copy["payment_history"])
        text = h.text()
        assert len(text.encode("utf-16-le")) // 2 <= 4096
        assert len(text.split("\n\n")) == MAX_PAYMENT_RECORDS + 2
        for status in statuses:
            assert f" · {copy[f'payment_{status}']}\n" in text
        for amount in {
            "ru": ("92233720368547758,07 RUB", "0 JPY", "0,00 EUR"),
            "en": ("92233720368547758.07 RUB", "0 JPY", "0.00 EUR"),
            "ar": (
                "\u2066٩٢٢٣٣٧٢٠٣٦٨٥٤٧٧٥٨٫٠٧ RUB\u2069",
                "\u2066٠ JPY\u2069",
                "\u2066٠٫٠٠ EUR\u2069",
            ),
        }[language]:
            assert copy["payment_sample_amount"].format(amount=amount) in text

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "records",
    [
        pytest.param((SAMPLE_PAYMENT, SAMPLE_PAYMENT), id="duplicate-id"),
        pytest.param((SAMPLE_PAYMENT,) * (MAX_PAYMENT_RECORDS + 1), id="oversize"),
        pytest.param([SAMPLE_PAYMENT], id="mutable-list"),
        pytest.param((object(),), id="malformed-entry"),
        pytest.param((replace(SAMPLE_PAYMENT, fixture_id="a" * 65),), id="oversize-id"),
        pytest.param((replace(SAMPLE_PAYMENT, fixture_id="https://example.invalid"),), id="url-id"),
        pytest.param((replace(SAMPLE_PAYMENT, fixture_id=""),), id="blank-id"),
        pytest.param(
            (replace(SAMPLE_PAYMENT, status=cast(PaymentStatus, "paid")),), id="raw-status"
        ),
        pytest.param(
            (replace(SAMPLE_PAYMENT, recorded_at=PAYMENT_DATE.replace(tzinfo=None)),),
            id="naive-date",
        ),
        pytest.param(
            (replace(SAMPLE_PAYMENT, recorded_at=SNAPSHOT_AT + timedelta(microseconds=1)),),
            id="future-date",
        ),
    ],
)
def test_payment_history_rejects_inconsistent_collections(records: object) -> None:
    history = PaymentHistory(OWNER, SNAPSHOT_AT, cast(tuple[PaymentRecord, ...], records))
    assert not valid_payment_history(history, OWNER)


@pytest.mark.parametrize(
    "amount",
    [
        pytest.param(SampleAmount(-1, SampleCurrency.USD, 2), id="negative"),
        pytest.param(SampleAmount(MAX_MINOR_UNITS + 1, SampleCurrency.USD, 2), id="overflow"),
        pytest.param(SampleAmount(True, SampleCurrency.USD, 2), id="bool-minor-units"),
        pytest.param(SampleAmount(cast(int, 12.5), SampleCurrency.USD, 2), id="fractional"),
        pytest.param(SampleAmount(1, SampleCurrency.JPY, 2), id="wrong-exponent"),
        pytest.param(SampleAmount(1, SampleCurrency.JPY, False), id="bool-exponent"),
        pytest.param(SampleAmount(1, cast(SampleCurrency, "GBP"), 2), id="unsupported-currency"),
    ],
)
def test_payment_history_rejects_invalid_sample_amounts(amount: SampleAmount) -> None:
    history = PaymentHistory(OWNER, SNAPSHOT_AT, (replace(SAMPLE_PAYMENT, sample_amount=amount),))
    assert not valid_payment_history(history, OWNER)


@pytest.mark.parametrize("failure", ["adapter", "wrong-type", "wrong-chat", "naive-snapshot"])
def test_payment_history_has_localized_retry_without_leaking_invalid_records(failure: str) -> None:
    class Unreliable(PaymentFixture):
        async def read_payment_history(self, chat_id: int, /) -> PaymentHistory:
            history = await super().read_payment_history(chat_id)
            if len(self.reads) > 1:
                return history
            if failure == "adapter":
                raise RuntimeError("synthetic source details")
            if failure == "wrong-type":
                return cast(PaymentHistory, object())
            if failure == "wrong-chat":
                return replace(history, chat_id=OWNER + 1)
            return replace(history, as_of=SNAPSHOT_AT.replace(tzinfo=None))

    async def scenario() -> None:
        source = Unreliable()
        h = Harness(payments=source, max_read_tasks=1)
        await subscription_menu(h, "ar")
        copy = COPY["ar"]
        await h.press(copy["profile"])
        await h.press(copy["payment_history"])
        assert h.text().endswith(copy["payments_unavailable"])
        assert h.labels() == [[copy["payments_retry"]], [copy["back"]]]
        assert "synthetic source details" not in h.text() and "USD" not in h.text()
        await h.press(copy["payments_retry"])
        assert copy["payment_paid"] in h.text() and source.reads == [OWNER, OWNER]
        assert len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_payment_history_requires_membership_current_owner_and_confirmed_loading() -> None:
    async def deny_edit(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic unconfirmed edit")

    async def scenario() -> None:
        source = PaymentFixture()
        membership = MutableMembership(Membership.NOT_MEMBER)
        h = Harness(
            onboarding=ChannelOnboarding(enabled=True), membership=membership, payments=source
        )
        copy = COPY["ru"]
        await h.start()
        assert copy["membership_not_member"] in h.text() and not source.reads
        assert copy["profile"] not in {button for row in h.labels() for button in row}
        membership.state = Membership.MEMBER
        await h.press(copy["membership_check"])
        await h.press(copy["profile"])
        action = h.tap(copy["payment_history"])
        original = h.current().message_id
        edits = len(h.transport.edits)
        await h.feed(action.model_copy(update={"from_user": user(OWNER + 1)}))
        await h.feed(action.model_copy(update={"message": message(99)}))
        assert not source.reads and len(h.transport.edits) == edits
        assert [answer.text for answer in h.transport.answers[-2:]] == [copy["stale"]] * 2

        h.transport.before_edit = deny_edit
        await h.feed(action)
        await h.feed(action)
        assert not source.reads and len(h.transport.edits) == edits + 1
        assert h.transport.answers[-1].text == copy["stale"]
        h.transport.before_edit = None
        membership.state = Membership.NOT_MEMBER
        await h.start()
        await h.press(copy["profile"])
        await h.press(copy["payment_history"])
        assert copy["payment_paid"] in h.text() and source.reads == [OWNER]
        assert membership.reads == [OWNER, OWNER]
        assert h.current().message_id == original and len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_payment_history_shares_read_capacity_with_devices() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        other = user(OWNER + 1)

        class PendingDevices(DeviceFixture):
            async def read_devices(self, chat_id: int, /) -> DeviceSnapshot:
                snapshot = await super().read_devices(chat_id)
                if len(self.reads) == 1:
                    await paused(snapshot)
                return replace(snapshot, chat_id=chat_id)

        source = PaymentFixture(replace(PAYMENT_HISTORY, chat_id=other.id))
        h = Harness(devices=PendingDevices(), payments=source, max_read_tasks=1, max_handlers=2)
        copy = COPY["ru"]
        await h.start()
        await h.start(other)
        await h.press(copy["subscription"])
        await h.feed(h.tap(copy["profile"], actor=other))
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press(copy["registered_devices"]))
            await paused.entered.wait()
            try:
                await h.feed(h.tap(copy["payment_history"], actor=other))
                assert h.text(other.id).endswith(copy["payments_unavailable"]) and not source.reads
                await h.feed(h.tap(copy["payments_retry"], actor=other))
                assert h.text(other.id).endswith(copy["payments_unavailable"]) and not source.reads
                assert h.text().endswith(copy["devices_loading"])
            finally:
                paused.release.set()
        await h.feed(h.tap(copy["payments_retry"], actor=other))
        assert copy["payment_paid"] in h.text(other.id) and source.reads == [other.id]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_payment_history_holds_handler_slot_through_read() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()

        class PendingHistory(PaymentFixture):
            async def read_payment_history(self, chat_id: int, /) -> PaymentHistory:
                history = await super().read_payment_history(chat_id)
                await paused(history)
                return history

        source = PendingHistory()
        h = Harness(payments=source, max_handlers=1, max_sessions=2)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["profile"])
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press(copy["payment_history"]))
            await paused.entered.wait()
            try:
                loading = h.current()
                answers, edits = len(h.transport.answers), len(h.transport.edits)
                await asyncio.gather(h.start(user(OWNER + 1)), h.press(copy["back"]))
                assert h.current() is loading and source.reads == [OWNER]
                assert len(h.transport.answers) == answers and len(h.transport.edits) == edits
                assert len(h.transport.sends) == 1
            finally:
                paused.release.set()
        assert copy["payment_paid"] in h.text()
        await h.start(user(OWNER + 2))
        assert set(h.transport.messages) == {OWNER, OWNER + 2}

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("interruption", ["back", "cancel", "timeout"])
def test_late_payment_history_is_discarded_and_shared_slot_recovers(
    interruption: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        expire = asyncio.Event()

        class PendingHistory(PaymentFixture):
            async def read_payment_history(self, chat_id: int, /) -> PaymentHistory:
                history = await super().read_payment_history(chat_id)
                if len(self.reads) == 1:
                    await paused(history)
                    return history
                return replace(history, records=())

        async def controlled_wait(
            tasks: tuple[asyncio.Task[navigation.FixtureResult], ...],
            *,
            timeout: float,
        ) -> tuple[
            set[asyncio.Task[navigation.FixtureResult]], set[asyncio.Task[navigation.FixtureResult]]
        ]:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            return await asyncio.wait(tasks, timeout=timeout)

        if interruption == "timeout":
            monkeypatch.setattr(navigation, "wait", controlled_wait)

        source = PendingHistory()
        h = Harness(payments=source, max_read_tasks=1, max_handlers=2, max_handlers_per_session=2)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["profile"])
        async with asyncio.TaskGroup() as tasks:
            read = tasks.create_task(h.press(copy["payment_history"]))
            await paused.entered.wait()
            try:
                assert h.text().endswith(copy["payments_loading"])
                if interruption == "timeout":
                    expire.set()
                    await read
                    retry = copy["payments_retry"]
                else:
                    if interruption == "cancel":
                        read.cancel()
                        with pytest.raises(asyncio.CancelledError):
                            await read
                    await h.press(copy["back"])
                    assert copy["profile_text"] in h.text()
                    retry = copy["payment_history"]
                await paused.cancelled.wait()
                await h.press(retry)
                assert h.text().endswith(copy["payments_unavailable"]) and source.reads == [OWNER]
                unavailable = h.current()
            finally:
                paused.release.set()
        await paused.finished.wait()
        await asyncio.sleep(0)  # Run the completed task's slot release callback.
        assert h.current() is unavailable
        assert all("USD" not in (edit.text or "") for edit in h.transport.edits)
        await h.press(copy["payments_retry"])
        assert h.text().endswith(copy["payments_empty"]) and source.reads == [OWNER, OWNER]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


ELIGIBLE_TRIAL = TrialSnapshot(OWNER, SNAPSHOT_AT, TrialStatus.ELIGIBLE, SNAPSHOT_AT)


class TrialFixture:
    def __init__(self, snapshot: TrialSnapshot = ELIGIBLE_TRIAL) -> None:
        self.snapshot = snapshot
        self.reads: list[int] = []

    async def read_trial(self, chat_id: int, /) -> TrialSnapshot:
        self.reads.append(chat_id)
        return self.snapshot


@pytest.mark.parametrize("status", list(TrialStatus))
@pytest.mark.parametrize("language", ["ru", "en", "ar"])
def test_trial_status_is_localized_read_only_and_returns_to_subscription(
    status: TrialStatus, language: str
) -> None:
    async def scenario() -> None:
        checked_at = (
            SNAPSHOT_AT if status in (TrialStatus.ELIGIBLE, TrialStatus.INELIGIBLE) else None
        )
        source = TrialFixture(TrialSnapshot(OWNER, SNAPSHOT_AT, status, checked_at))
        h = Harness(trial=source)
        await subscription_menu(h, language)
        copy = COPY[language]
        message_id = h.current().message_id
        await h.press(copy["subscription"])
        action = h.tap(copy["trial"])
        await h.feed(action)
        assert h.text().split("\n\n") == [copy["demo"], copy["trial"], copy[f"trial_{status}"]]
        assert h.labels() == [[copy["back"]]] and source.reads == [OWNER]
        markup = h.current().reply_markup
        assert markup is not None and all(
            button.url is None for row in markup.inline_keyboard for button in row
        )
        await h.feed(action)
        assert h.transport.answers[-1].text == copy["stale"] and source.reads == [OWNER]
        await h.press(copy["back"])
        assert copy["subscription"] in h.text()
        assert h.labels() == [
            [copy["configure"]],
            [copy["registered_devices"]],
            [copy["trial"]],
            [copy["back"]],
        ]
        assert h.current().message_id == message_id and len(h.transport.sends) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "subscription", [SubscriptionStatus.ACTIVE, SubscriptionStatus.NONE, SubscriptionStatus.UNKNOWN]
)
def test_trial_default_unknown_regardless_of_subscription(subscription: SubscriptionStatus) -> None:
    async def scenario() -> None:
        source = SubscriptionFixture(SubscriptionSnapshot(OWNER, SNAPSHOT_AT, subscription))
        h = Harness(subscription=source)
        copy = COPY["ru"]
        await h.start(user(language="ar"))
        await h.press(copy["subscription"])
        assert copy[f"subscription_{subscription}"] in h.text()
        edits = len(h.transport.edits)
        await h.press(copy["trial"])
        assert h.text().split("\n\n") == [copy["demo"], copy["trial"], copy["trial_unknown"]]
        assert len(h.transport.edits) == edits + 1 and h.labels() == [[copy["back"]]]
        await h.press(copy["back"])
        assert copy[f"subscription_{subscription}"] in h.text() and source.reads == [OWNER, OWNER]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "snapshot",
    [
        pytest.param(object(), id="wrong-type"),
        pytest.param(replace(ELIGIBLE_TRIAL, chat_id=OWNER + 1), id="wrong-owner"),
        pytest.param(
            replace(ELIGIBLE_TRIAL, status=cast(TrialStatus, "eligible")), id="raw-status"
        ),
        pytest.param(
            replace(ELIGIBLE_TRIAL, as_of=SNAPSHOT_AT.replace(tzinfo=None)), id="naive-snapshot"
        ),
        pytest.param(
            replace(ELIGIBLE_TRIAL, checked_at=SNAPSHOT_AT.replace(tzinfo=None)), id="naive-check"
        ),
        pytest.param(replace(ELIGIBLE_TRIAL, status=TrialStatus.PENDING), id="pending-with-check"),
        pytest.param(replace(ELIGIBLE_TRIAL, status=TrialStatus.UNKNOWN), id="unknown-with-check"),
        pytest.param(replace(ELIGIBLE_TRIAL, checked_at=None), id="eligible-without-check"),
        pytest.param(
            replace(ELIGIBLE_TRIAL, status=TrialStatus.INELIGIBLE, checked_at=None),
            id="ineligible-without-check",
        ),
        pytest.param(
            replace(ELIGIBLE_TRIAL, checked_at=SNAPSHOT_AT + timedelta(microseconds=1)),
            id="future-check",
        ),
        pytest.param(
            replace(ELIGIBLE_TRIAL, checked_at=SNAPSHOT_AT - timedelta(minutes=5)),
            id="stale-at-boundary",
        ),
        pytest.param(
            replace(
                ELIGIBLE_TRIAL,
                status=TrialStatus.INELIGIBLE,
                checked_at=SNAPSHOT_AT - timedelta(minutes=6),
            ),
            id="stale-ineligible",
        ),
    ],
)
def test_trial_rejects_invalid_snapshot_and_recovers_with_fresh_retry(snapshot: object) -> None:
    async def scenario() -> None:
        source = TrialFixture(cast(TrialSnapshot, snapshot))
        h = Harness(trial=source, max_read_tasks=1)
        await subscription_menu(h, "ar")
        copy = COPY["ar"]
        await h.press(copy["subscription"])
        await h.press(copy["trial"])
        assert h.text().endswith(copy["trial_unavailable"])
        assert h.labels() == [[copy["trial_retry"]], [copy["back"]]]
        source.snapshot = replace(
            ELIGIBLE_TRIAL,
            checked_at=SNAPSHOT_AT - timedelta(minutes=5) + timedelta(microseconds=1),
        )
        await h.press(copy["trial_retry"])
        assert h.text().endswith(copy["trial_eligible"]) and source.reads == [OWNER, OWNER]

    asyncio.run(scenario())


def test_trial_retry_cannot_override_known_subscription_with_eligible_fixture() -> None:
    async def scenario() -> None:
        trial = TrialFixture()
        h = Harness(subscription=SubscriptionFixture(SUBSCRIPTION), trial=trial)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        assert copy["subscription_active"] in h.text()
        await h.press(copy["trial"])
        assert h.text().endswith(copy["trial_unavailable"])
        await h.press(copy["trial_retry"])
        assert h.text().endswith(copy["trial_unavailable"]) and trial.reads == [OWNER] * 2
        trial.snapshot = replace(ELIGIBLE_TRIAL, status=TrialStatus.INELIGIBLE)
        await h.press(copy["trial_retry"])
        assert h.text().endswith(copy["trial_ineligible"])
        await h.press(copy["back"])
        assert (
            copy["subscription_active"] in h.text() and copy["registered_devices"] in h.labels()[1]
        )

    asyncio.run(scenario())


def test_trial_requires_admitted_owned_chat_and_confirmed_loading() -> None:
    async def uncertain_edit(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic unconfirmed edit")

    async def scenario() -> None:
        source = TrialFixture()
        membership = MutableMembership(Membership.NOT_MEMBER)
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=membership, trial=source)
        copy = COPY["ru"]
        await h.start()
        assert copy["membership_not_member"] in h.text() and not source.reads
        assert all(copy["subscription"] not in row for row in h.labels())
        membership.state = Membership.MEMBER
        await h.press(copy["membership_check"])
        await h.press(copy["subscription"])
        action = h.tap(copy["trial"])
        edits = len(h.transport.edits)
        await h.feed(action.model_copy(update={"from_user": user(OWNER + 1)}))
        await h.feed(action.model_copy(update={"message": message(99)}))
        assert not source.reads and len(h.transport.edits) == edits
        assert [answer.text for answer in h.transport.answers[-2:]] == [copy["stale"]] * 2

        h.transport.before_edit = uncertain_edit
        await h.feed(action)
        await h.feed(action)
        assert not source.reads and len(h.transport.edits) == edits + 1
        assert h.transport.answers[-1].text == copy["stale"]
        h.transport.before_edit = None
        await h.start()
        await h.press(copy["subscription"])
        await h.press(copy["trial"])
        assert h.text().endswith(copy["trial_eligible"]) and source.reads == [OWNER]
        assert membership.reads == [OWNER, OWNER] and len(h.transport.sends) == 1

    asyncio.run(scenario())


def test_trial_adapter_failure_is_redacted_and_retry_reuses_read_slot() -> None:
    class FailingTrial(TrialFixture):
        async def read_trial(self, chat_id: int, /) -> TrialSnapshot:
            result = await super().read_trial(chat_id)
            if len(self.reads) == 1:
                raise RuntimeError("synthetic private adapter detail")
            return result

    async def scenario() -> None:
        source = FailingTrial(TrialSnapshot(OWNER, SNAPSHOT_AT, TrialStatus.PENDING))
        h = Harness(trial=source, max_read_tasks=1)
        await subscription_menu(h, "en")
        copy = COPY["en"]
        await h.press(copy["subscription"])
        await h.press(copy["trial"])
        assert h.text().endswith(copy["trial_unavailable"])
        assert h.labels() == [[copy["trial_retry"]], [copy["back"]]]
        assert all(
            "synthetic private adapter detail" not in (edit.text or "")
            for edit in h.transport.edits
        )
        await h.press(copy["trial_retry"])
        assert h.text().endswith(copy["trial_pending"]) and source.reads == [OWNER, OWNER]

    asyncio.run(scenario())


def test_trial_share_read_and_handler_capacity_with_payment_history() -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        other = user(OWNER + 1)

        class PendingTrial(TrialFixture):
            async def read_trial(self, chat_id: int, /) -> TrialSnapshot:
                result = await super().read_trial(chat_id)
                await paused(result)
                return result

        payments = PaymentFixture(replace(PAYMENT_HISTORY, chat_id=other.id))
        source = PendingTrial()
        h = Harness(payments=payments, trial=source, max_read_tasks=1, max_handlers_per_session=1)
        copy = COPY["ru"]
        await h.start()
        await h.start(other)
        await h.press(copy["subscription"])
        await h.feed(h.tap(copy["profile"], actor=other))
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.press(copy["trial"]))
            await paused.entered.wait()
            try:
                loading = h.current()
                edits = len(h.transport.edits)
                await h.press(copy["back"])
                assert h.current() is loading and len(h.transport.edits) == edits
                await h.feed(h.tap(copy["payment_history"], actor=other))
                assert (
                    h.text(other.id).endswith(copy["payments_unavailable"]) and not payments.reads
                )
                assert h.text().endswith(copy["trial_loading"]) and source.reads == [OWNER]
            finally:
                paused.release.set()
        await h.feed(h.tap(copy["payments_retry"], actor=other))
        assert copy["payment_paid"] in h.text(other.id) and payments.reads == [other.id]
        assert h.text().endswith(copy["trial_eligible"])
        await h.press(copy["back"])
        assert copy["subscription"] in h.text()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("interruption", ["back", "cancel", "timeout"])
def test_late_trial_result_cannot_replace_newer_frame(
    interruption: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        paused = PausedAttempt()
        expire = asyncio.Event()

        class PendingTrial(TrialFixture):
            async def read_trial(self, chat_id: int, /) -> TrialSnapshot:
                result = await super().read_trial(chat_id)
                if len(self.reads) == 1:
                    await paused(result)
                    return result
                return TrialSnapshot(chat_id, SNAPSHOT_AT, TrialStatus.PENDING)

        async def controlled_wait(
            tasks: tuple[asyncio.Task[navigation.FixtureResult], ...],
            *,
            timeout: float,
        ) -> tuple[
            set[asyncio.Task[navigation.FixtureResult]], set[asyncio.Task[navigation.FixtureResult]]
        ]:
            if not paused.entered.is_set():
                await paused.entered.wait()
                await expire.wait()
                timeout = 0
            return await asyncio.wait(tasks, timeout=timeout)

        if interruption == "timeout":
            monkeypatch.setattr(navigation, "wait", controlled_wait)

        source = PendingTrial()
        h = Harness(trial=source, max_read_tasks=1, max_handlers_per_session=2)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["subscription"])
        async with asyncio.TaskGroup() as tasks:
            read = tasks.create_task(h.press(copy["trial"]))
            await paused.entered.wait()
            try:
                assert h.text().endswith(copy["trial_loading"])
                if interruption == "timeout":
                    expire.set()
                    await read
                    assert h.text().endswith(copy["trial_unavailable"])
                    retry = copy["trial_retry"]
                else:
                    if interruption == "cancel":
                        read.cancel()
                        with pytest.raises(asyncio.CancelledError):
                            await read
                    await h.press(copy["back"])
                    assert copy["subscription"] in h.text()
                    retry = copy["trial"]
                await paused.cancelled.wait()
                await h.press(retry)
                assert h.text().endswith(copy["trial_unavailable"]) and source.reads == [OWNER]
                unavailable = h.current()
            finally:
                paused.release.set()
        await paused.finished.wait()
        await asyncio.sleep(0)  # Run the completed task's slot release callback.
        assert h.current() is unavailable
        assert all(copy["trial_eligible"] not in (edit.text or "") for edit in h.transport.edits)
        await h.press(copy["trial_retry"])
        assert h.text().endswith(copy["trial_pending"]) and source.reads == [OWNER, OWNER]

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


async def open_notifications(
    h: Harness, language: str = "ru", *, actor: User | None = None
) -> None:
    copy = COPY[language]
    await h.feed(h.tap(copy["profile"], actor=actor))
    await h.feed(h.tap(copy["notifications"], actor=actor))


@pytest.mark.parametrize("language", ["ru", "en", "ar"])
def test_notification_choices_are_localized_available_and_edit_first(language: str) -> None:
    async def scenario() -> None:
        h = Harness()
        copy = COPY[language]
        await subscription_menu(h, language)
        original = h.current().message_id
        assert copy["notifications"] not in {button for row in h.labels() for button in row}
        await open_notifications(h, language)
        sections = [
            copy["demo"],
            copy["notifications"],
            copy["service_notices"],
            copy["marketing_notices"],
            copy["marketing_demo"],
        ]
        choices = [[copy["marketing_enable"]], [copy["marketing_disable"]], [copy["back"]]]
        assert h.text().split("\n\n") == [*sections, copy["marketing_unset"]]
        for action, state in (
            ("marketing_enable", "marketing_opted_in"),
            ("marketing_disable", "marketing_opted_out"),
            ("marketing_enable", "marketing_opted_in"),
            ("marketing_disable", "marketing_opted_out"),
        ):
            assert h.labels() == choices
            await h.press(copy[action])
            assert h.text().split("\n\n") == [*sections, copy[state]]
        assert h.labels() == choices
        await h.press(copy["back"])
        assert copy["profile_text"] in h.text()
        await h.press(copy["notifications"])
        assert h.text().endswith(copy["marketing_opted_out"])
        await h.press(copy["back"])
        await h.press(copy["back"])
        await h.press(copy["subscription"])
        await h.press(copy["configure"])
        assert h.text().split("\n\n")[1] == copy["terms"]
        await h.start()
        await open_notifications(h, language)
        assert h.text().endswith(copy["marketing_opted_out"])
        assert h.current().message_id == original and len(h.transport.sends) == 1
        assert all(
            edit.message_id == original and edit.parse_mode is None for edit in h.transport.edits
        )
        assert not h.transport.lookups

    asyncio.run(scenario())


def test_demo_marketing_choice_survives_language_change_and_has_no_persistent_state() -> None:
    async def scenario() -> None:
        h = Harness()
        ru, ar = COPY["ru"], COPY["ar"]
        await h.start()
        await open_notifications(h)
        await h.press(ru["marketing_enable"])
        await h.press(ru["back"])
        await h.press(ru["interface_language"])
        await h.press("العربية")
        await h.press(ar["notifications"])
        assert h.text().endswith(ar["marketing_opted_in"])
        await h.start(user(language="en"))
        await open_notifications(h, "ar")
        assert h.text().endswith(ar["marketing_opted_in"])
        fresh = Harness()
        await fresh.start()
        await open_notifications(fresh)
        assert fresh.text().endswith(ru["marketing_unset"])

    asyncio.run(scenario())


def test_notification_choices_require_owned_confirmed_frame_and_keep_admission() -> None:
    async def scenario() -> None:
        other = user(OWNER + 1)
        membership = MutableMembership(Membership.NOT_MEMBER)
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=membership)
        copy = COPY["ru"]
        await h.start()
        assert h.text().endswith(copy["membership_not_member"])
        assert copy["profile"] not in {button for row in h.labels() for button in row}
        membership.state = Membership.MEMBER
        await h.press(copy["membership_check"])
        await h.start(other)
        await open_notifications(h)
        await open_notifications(h, actor=other)
        assert h.text().endswith(copy["marketing_unset"])
        own_enable = h.tap(copy["marketing_enable"])
        other_disable = h.tap(copy["marketing_disable"], actor=other)
        edits = len(h.transport.edits)
        for invalid in (
            own_enable.model_copy(update={"from_user": other}),
            own_enable.model_copy(update={"message": h.current(other.id), "from_user": other}),
            own_enable.model_copy(update={"message": message(99)}),
        ):
            await h.feed(invalid)
            assert h.transport.answers[-1].text == copy["stale"]
        assert len(h.transport.edits) == edits
        await h.press(copy["back"])
        await h.feed(own_enable)
        assert h.transport.answers[-1].text == copy["stale"]
        await h.press(copy["notifications"])
        assert h.text().endswith(copy["marketing_unset"])
        await h.press(copy["marketing_enable"])
        assert h.text().endswith(copy["marketing_opted_in"])
        assert h.text(other.id).endswith(copy["marketing_unset"])
        await h.feed(other_disable)
        assert h.text(other.id).endswith(copy["marketing_opted_out"])
        membership.state = Membership.NOT_MEMBER
        await h.start()
        await open_notifications(h)
        assert h.text().endswith(copy["marketing_opted_in"])
        assert membership.reads == [OWNER, OWNER, other.id]

    asyncio.run(scenario())


def test_concurrent_notification_choices_from_one_keyboard_commit_at_most_once() -> None:
    async def scenario() -> None:
        h = Harness()
        copy = COPY["ru"]
        await h.start()
        await open_notifications(h)
        options = [h.tap(copy[key]) for key in ("marketing_enable", "marketing_disable")]
        entered, release = asyncio.Event(), asyncio.Event()

        async def pause_first_edit(request: EditMessageText) -> None:
            if (request.text or "").endswith(copy["marketing_updating"]):
                entered.set()
                await release.wait()

        before = len(h.transport.edits)
        h.transport.before_edit = pause_first_edit
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.feed(options[0]))
            await entered.wait()
            tasks.create_task(h.feed(options[1]))
            await asyncio.sleep(0)
            release.set()
        assert len(h.transport.edits) == before + 2
        assert h.transport.answers[-1].text == copy["stale"]
        assert h.text().endswith(copy["marketing_opted_in"])
        await h.press(copy["marketing_enable"])
        assert len(h.transport.edits) == before + 3
        assert h.text().endswith(copy["marketing_opted_in"])

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("phase", ["updating", "opted_out"])
def test_lost_notification_edit_response_preserves_only_committed_choice(phase: str) -> None:
    async def scenario() -> None:
        h = Harness()
        copy = COPY["ru"]
        await h.start()
        await open_notifications(h)
        await h.press(copy["marketing_enable"])
        action = h.tap(copy["marketing_disable"])
        before = len(h.transport.edits)

        async def lose_response(request: EditMessageText) -> None:
            if (request.text or "").endswith(copy[f"marketing_{phase}"]):
                raise TelegramNetworkError(request, "synthetic lost edit response")

        h.transport.after_edit = lose_response
        await h.feed(action)
        assert h.text().endswith(copy[f"marketing_{phase}"])
        if phase == "updating":
            assert h.labels() == [[copy["back"]]]
        edits = len(h.transport.edits)
        for stale_action in (action, h.tap(copy["back"])):
            await h.feed(stale_action)
            assert h.transport.answers[-1].text == copy["stale"]
        assert len(h.transport.edits) == edits == before + (1 if phase == "updating" else 2)
        h.transport.after_edit = None
        await h.start()
        await open_notifications(h)
        expected = "marketing_opted_in" if phase == "updating" else "marketing_opted_out"
        assert h.text().endswith(copy[expected])
        assert len(h.transport.sends) == 1 and not h.transport.lookups

    asyncio.run(scenario())


@pytest.mark.parametrize("phase", ["updating", "opted_out"])
def test_cancelled_notification_edit_shares_handler_slots_and_ignores_late_result(
    phase: str,
) -> None:
    async def scenario() -> None:
        h = Harness(max_handlers=1)
        other = user(OWNER + 1)
        copy = COPY["ru"]
        await h.start()
        await open_notifications(h)
        await h.press(copy["marketing_enable"])
        action = h.tap(copy["marketing_disable"])
        paused = PausedAttempt()

        async def pause_response(request: EditMessageText) -> None:
            if (request.text or "").endswith(copy[f"marketing_{phase}"]):
                await paused(request)

        h.transport.after_edit = pause_response
        async with asyncio.TaskGroup() as tasks:
            change = tasks.create_task(h.feed(action))
            await paused.entered.wait()
            try:
                assert h.text().endswith(copy[f"marketing_{phase}"])
                edits = len(h.transport.edits)
                await h.start(other)
                await h.feed(action)
                assert len(h.transport.sends) == 1 and len(h.transport.edits) == edits
                change.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await change
                await paused.cancelled.wait()
                await h.start()
                await h.feed(h.tap(copy["back"]))
                assert h.transport.answers[-1].text == copy["stale"]
                assert len(h.transport.sends) == 1 and len(h.transport.edits) == edits
            finally:
                paused.release.set()
        await paused.finished.wait()
        await h.start()
        await open_notifications(h)
        expected = "marketing_opted_in" if phase == "updating" else "marketing_opted_out"
        assert h.text().endswith(copy[expected])
        await h.start(other)
        await open_notifications(h, actor=other)
        assert h.text(other.id).endswith(copy["marketing_unset"])

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("phase", ["updating", "opted_out"])
def test_notification_edit_cooldown_preserves_state_and_navigation(
    phase: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 0
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: now)

    async def scenario() -> None:
        nonlocal now
        h = Harness()
        copy = COPY["ru"]
        await h.start()
        await open_notifications(h)
        await h.press(copy["marketing_enable"])
        action = h.tap(copy["marketing_disable"])

        async def limit_edit(request: EditMessageText) -> None:
            if (request.text or "").endswith(copy[f"marketing_{phase}"]):
                raise TelegramRetryAfter(request, "synthetic rate limit", retry_after=3)

        h.transport.before_edit = limit_edit
        await h.feed(action)
        h.transport.before_edit = None
        visible = "marketing_opted_in" if phase == "updating" else "marketing_updating"
        assert h.text().endswith(copy[visible])
        edits = len(h.transport.edits)
        now = 2_999_999_999
        await h.feed(action)
        await h.press(copy["back"])
        await h.start()
        assert len(h.transport.edits) == edits and h.text().endswith(copy[visible])
        now = 3_000_000_000
        await h.press(copy["back"])
        assert copy["profile_text"] in h.text()
        await h.press(copy["notifications"])
        expected = "marketing_opted_in" if phase == "updating" else "marketing_opted_out"
        assert h.text().endswith(copy[expected])
        assert len(h.transport.sends) == 1 and not h.transport.lookups

    asyncio.run(scenario())


class IdleClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.mark.parametrize("timeout", [0, -0.1, True, "10", float("inf"), float("nan")])
def test_idle_reclamation_requires_a_positive_finite_threshold(timeout: object) -> None:
    with pytest.raises(ValueError, match="Session idle timeout must be finite and positive"):
        BotNavigation(FakeTransport(), idle_timeout=cast(float, timeout))


def test_idle_reclamation_is_disabled_by_default() -> None:
    async def scenario() -> None:
        clock = Mock(return_value=0.0)
        h = Harness(max_sessions=1, idle_clock=clock)
        await h.start()
        first = h.current()
        clock.return_value = 100_000.0

        await h.start(user(OWNER + 1))
        assert h.current() is first and len(h.transport.sends) == 1
        assert not h.transport.edits and not h.transport.lookups
        await h.press(COPY["ru"]["help"])
        assert h.current().message_id == first.message_id
        clock.assert_not_called()

    asyncio.run(scenario())


def test_idle_reclamation_requires_valid_new_start_at_threshold_under_pressure() -> None:
    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=2, idle_timeout=10, idle_clock=clock)
        second, third = user(OWNER + 1), user(OWNER + 2)
        await h.start()
        original = h.current()
        stale = h.tap(COPY["ru"]["help"]).model_copy(update={"data": "pv:stale"})

        clock.now = 5.0
        await h.start(second)
        clock.now = 9.999
        await h.start(third)
        assert len(h.transport.sends) == 2

        clock.now = 10.0
        await h.feed(stale)
        await h.feed(stale.model_copy(update={"from_user": third}))
        await h.start(third, chat_id=OWNER)
        assert len(h.transport.sends) == 2
        assert h.current() is original and not h.transport.edits and not h.transport.lookups
        await h.start(third)
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, second.id, third.id]
        assert h.current() is original and not h.transport.edits and not h.transport.lookups

        await h.feed(h.tap(COPY["ru"]["help"], actor=second))
        assert COPY["ru"]["help_text"] in h.text(second.id)
        await h.feed(stale)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]

    asyncio.run(scenario())


@pytest.mark.parametrize("activity", ["tie", "callbacks", "start"])
def test_idle_reclamation_selects_oldest_eligible_chat(activity: str) -> None:
    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=2, idle_timeout=10, idle_clock=clock)
        older_id, newer_id, newcomer = user(), user(OWNER + 1), user(OWNER + 2)
        await h.start(newer_id)
        await h.start(older_id)
        clock.now = 1.0
        if activity == "callbacks":
            await h.press(COPY["ru"]["help"])
            await h.press(COPY["ru"]["back"])
        elif activity == "start":
            await h.start(older_id)
        first_edit_count = len(h.transport.edits)
        both = {actor.id: h.tap(COPY["ru"]["help"], actor=actor) for actor in (older_id, newer_id)}

        clock.now = 11.0
        await h.start(newcomer)
        assert len(h.transport.edits) == first_edit_count
        evicted = older_id if activity == "tie" else newer_id
        retained = newer_id if activity == "tie" else older_id
        await h.feed(both[evicted.id])
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        await h.feed(both[retained.id])
        assert h.transport.answers[-1].text is None
        assert COPY["ru"]["help_text"] in h.text(retained.id)
        assert len(h.transport.sends) == 3 and not h.transport.lookups

    asyncio.run(scenario())


@pytest.mark.parametrize("reuse_message_id", [False, True])
def test_reclaimed_callback_stays_stale_after_same_chat_returns(
    reuse_message_id: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Force the same frame nonce on both incarnations to exercise the generation.
    monkeypatch.setattr(screens, "token_urlsafe", lambda _: "fixed-test-nonce")

    async def scenario() -> None:
        clock = IdleClock()
        other = user(OWNER + 1)
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        await h.start()
        original = h.current()
        old_action = h.tap(COPY["ru"]["profile"])
        clock.now = 5.0
        await h.start(other)
        await h.feed(old_action)
        assert h.transport.answers[-1].text == COPY["ru"]["stale"]
        assert h.current() is original and not h.transport.edits

        if reuse_message_id:
            h.transport.ids = count(original.message_id)
        clock.now = 10.0
        await h.start()
        current = h.current()
        assert (current.message_id == original.message_id) is reuse_message_id
        new_action = h.tap(COPY["ru"]["profile"])
        assert old_action.data != new_action.data
        for action in (old_action, old_action.model_copy(update={"message": current})):
            await h.feed(action)
            assert h.transport.answers[-1].text == COPY["ru"]["stale"]
            assert h.current() is current and not h.transport.edits

        await h.feed(new_action)
        assert COPY["ru"]["profile_text"] in h.text()
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, other.id, OWNER]
        assert len(h.transport.edits) == 1 and not h.transport.lookups

    asyncio.run(scenario())


def test_idle_reclamation_keeps_session_if_keyboard_generation_is_exhausted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(navigation, "_MAX_SESSION_GENERATION", 1)

    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        await h.start()
        current = h.current()
        clock.now = 5.0
        await h.start(user(OWNER + 1))
        assert h.current() is current and len(h.transport.sends) == 1
        await h.press(COPY["ru"]["help"])
        assert COPY["ru"]["help_text"] in h.text()
        assert h.current().message_id == current.message_id and not h.transport.lookups

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "state", ["language", "opt_in", "opt_out", "membership", "away", "selected_home"]
)
def test_idle_reclamation_preserves_stateful_sessions(state: str) -> None:
    async def scenario() -> None:
        clock = IdleClock()
        membership = MutableMembership(Membership.MEMBER)
        h = Harness(
            max_sessions=1,
            idle_timeout=5.0,
            idle_clock=clock,
            onboarding=ChannelOnboarding(enabled=state == "membership"),
            membership=membership,
        )
        copy = COPY["ru"]
        await h.start()
        if state == "language":
            await h.open_languages()
            await h.press("English")
            await h.press(COPY["en"]["back"])
        elif state in ("opt_in", "opt_out"):
            await open_notifications(h)
            await h.press(copy["marketing_enable" if state == "opt_in" else "marketing_disable"])
            await h.press(copy["back"])
            await h.press(copy["back"])
        elif state == "away":
            await h.press(copy["profile"])
        elif state == "selected_home":
            await h.press(copy["subscription"])
            await h.press(copy["configure"])
            await h.press(copy["days"].format(value="90"))
            await h.press("3")
            await h.press(copy["home"])
            assert copy["home"] in h.text()

        before = h.current()
        edits = len(h.transport.edits)
        clock.now = 50.0
        await asyncio.gather(h.start(user(OWNER + 1)), h.start(user(OWNER + 2)))
        assert h.current() is before
        assert len(h.transport.sends) == 1 and len(h.transport.edits) == edits
        assert not h.transport.lookups

        await h.start()
        assert h.current().message_id == before.message_id and len(h.transport.sends) == 1
        assert not h.transport.lookups
        if state == "membership":
            assert membership.reads == [OWNER]
        elif state == "language":
            assert COPY["en"]["home"] in h.text()
        elif state in ("opt_in", "opt_out"):
            await open_notifications(h)
            assert h.text().endswith(
                copy["marketing_opted_in" if state == "opt_in" else "marketing_opted_out"]
            )

    asyncio.run(scenario())


def test_overlapping_new_starts_cannot_share_a_reclaimed_slot() -> None:
    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        await h.start()
        clock.now = 5.0
        accepted, rejected = user(OWNER + 1), user(OWNER + 2)
        blocked = PausedAttempt()
        h.transport.after_send = blocked
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.start(accepted))
            await blocked.entered.wait()
            try:
                clock.now = 50.0
                await h.start(rejected)
                assert [sent.chat_id for sent in h.transport.sends] == [OWNER, accepted.id]
                assert not h.transport.edits and not h.transport.lookups
            finally:
                blocked.release.set()

        await h.feed(h.tap(COPY["ru"]["help"], actor=accepted))
        assert COPY["ru"]["help_text"] in h.text(accepted.id)

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_idle_reclamation_protects_active_callback_and_its_ack_after_cancellation() -> None:
    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        other = user(OWNER + 1)
        await h.start()
        action = h.tap(COPY["ru"]["help"])
        blocked = PausedAttempt()
        h.transport.on_answer = blocked
        async with asyncio.TaskGroup() as tasks:
            callback = tasks.create_task(h.feed(action))
            await blocked.entered.wait()
            try:
                clock.now = 50.0
                await h.start(other)
                assert len(h.transport.sends) == 1
                callback.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await callback
                await blocked.cancelled.wait()
                await h.start(other)
                assert len(h.transport.sends) == 1 and not h.transport.edits
            finally:
                blocked.release.set()

        await blocked.finished.wait()
        await asyncio.sleep(0)
        await h.start(other)
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, other.id]
        assert not h.transport.edits and not h.transport.lookups

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("interrupt", ["navigate", "cancel", "timeout"])
def test_idle_reclamation_waits_for_detached_fixture_read(interrupt: str) -> None:
    async def scenario() -> None:
        clock = IdleClock()
        other = user(OWNER + 1)
        blocked = PausedAttempt()

        class DelayedSubscription:
            async def read_subscription(self, user_id: int, /) -> SubscriptionSnapshot:
                await blocked(user_id)
                return SUBSCRIPTION

        h = Harness(
            max_sessions=1,
            idle_timeout=5.0,
            idle_clock=clock,
            subscription=DelayedSubscription(),
            timeout=0.01 if interrupt == "timeout" else 1.0,
        )
        copy = COPY["ru"]
        await h.start()
        async with asyncio.TaskGroup() as tasks:
            read = tasks.create_task(h.press(copy["subscription"]))
            await blocked.entered.wait()
            try:
                if interrupt == "cancel":
                    read.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await read
                elif interrupt == "timeout":
                    await read
                await h.start()
                await blocked.cancelled.wait()
                home = h.current()
                edits = len(h.transport.edits)

                clock.now = 50.0
                await h.start(other)
                assert len(h.transport.sends) == 1 and len(h.transport.edits) == edits
                assert h.current() is home and not h.transport.lookups
            finally:
                blocked.release.set()

        await blocked.finished.wait()
        await asyncio.sleep(0)
        assert h.current() is home and len(h.transport.edits) == edits
        await h.start(other)
        clock.now = 55.0
        await h.start()
        assert h.current().message_id != home.message_id
        assert COPY["ru"]["home"] in h.text()
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, other.id, OWNER]
        assert len(h.transport.edits) == edits and not h.transport.lookups

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("mutation", ["send", "edit"])
def test_idle_reclamation_preserves_uncertain_delivery_and_explicit_recovery(mutation: str) -> None:
    async def scenario() -> None:
        clock = IdleClock()
        other = user(OWNER + 1)
        blocked = PausedAttempt()
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        if mutation == "edit":
            await h.start()
            h.transport.after_edit = blocked
        else:
            h.transport.after_send = blocked

        async with asyncio.TaskGroup() as tasks:
            owner = tasks.create_task(h.start())
            await blocked.entered.wait()
            try:
                applied = h.current()
                owner.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await owner
                await blocked.cancelled.wait()
                clock.now = 50.0
                await h.start(other)
                assert h.current() is applied and len(h.transport.sends) == 1
                assert not h.transport.lookups and len(h.transport.edits) == (mutation == "edit")
            finally:
                blocked.release.set()

        await blocked.finished.wait()
        await h.start(other)
        assert len(h.transport.sends) == 1 and not h.transport.lookups
        assert len(h.transport.edits) == (mutation == "edit")

        h.transport.after_edit = None
        h.transport.after_send = None
        original = h.transport.sends[0]
        h.transport.send_resolutions[id(original)] = applied
        await h.start()
        assert h.current().message_id == applied.message_id
        assert len(h.transport.sends) == 1
        assert h.transport.edits[-1].message_id == applied.message_id
        assert h.transport.lookups == ([original] if mutation == "send" else [])
        await h.press(COPY["ru"]["help"])
        assert COPY["ru"]["help_text"] in h.text()

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_idle_reclamation_can_remove_an_exactly_rejected_initial_send() -> None:
    async def reject(request: SendMessage) -> None:
        raise SendRejected(request)

    async def scenario() -> None:
        clock = IdleClock()
        other = user(OWNER + 1)
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        h.transport.before_send = reject
        await h.start()
        assert not h.transport.messages
        h.transport.before_send = None
        clock.now = 5.0
        await h.start(other)
        assert COPY["ru"]["home"] in h.text(other.id)
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, other.id]
        assert not h.transport.edits and not h.transport.lookups

    asyncio.run(scenario())


def test_idle_reclamation_keeps_confirmed_home_until_cooldown_expires(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = IdleClock()
    monkeypatch.setattr(delivery, "monotonic_ns", lambda: int(clock.now * 1_000_000_000))

    async def limit(request: EditMessageText) -> None:
        raise TelegramRetryAfter(request, "synthetic rate limit", retry_after=10)

    async def scenario() -> None:
        other = user(OWNER + 1)
        h = Harness(max_sessions=1, idle_timeout=5.0, idle_clock=clock)
        await h.start()
        current = h.current()
        h.transport.before_edit = limit
        await h.start()
        clock.now = 9.999
        await h.start(other)
        assert h.current() is current and len(h.transport.sends) == 1
        assert len(h.transport.edits) == 1 and not h.transport.lookups

        clock.now = 10.0
        await h.start(other)
        assert [sent.chat_id for sent in h.transport.sends] == [OWNER, other.id]
        assert h.current() is current and len(h.transport.edits) == 1
        assert not h.transport.lookups

    asyncio.run(scenario())


HELP_TOPIC_KEYS = (
    "help_subscription",
    "help_usage",
    "help_connection",
    "help_refunds",
    "help_privacy",
)


def assert_help_keyboard(h: Harness, labels: list[str]) -> None:
    markup = h.current().reply_markup
    assert markup is not None
    assert h.labels() == [[label] for label in labels]
    for row in markup.inline_keyboard:
        assert set(row[0].model_dump(exclude_none=True)) == {"text", "callback_data"}


@pytest.mark.parametrize(
    ("language", "heading", "privacy_label"),
    [
        ("ru", "Помощь", "Приватность и удаление аккаунта"),
        ("en", "Help", "Privacy and account deletion"),
        ("ar", "المساعدة", "الخصوصية وحذف الحساب"),
    ],
)
def test_structured_help_localizes_every_topic_without_reading_fixtures(
    language: str, heading: str, privacy_label: str
) -> None:
    async def scenario() -> None:
        reads = {
            name: AsyncMock(name=name)
            for name in (
                "read_quote",
                "read_membership",
                "read_subscription",
                "read_devices",
                "read_payment_history",
                "read_trial",
            )
        }
        source = Mock(**reads)
        h = Harness(
            source,
            membership=source,
            subscription=source,
            devices=source,
            payments=source,
            trial=source,
        )
        await subscription_menu(h, language)
        copy = COPY[language]
        original = h.current().message_id
        edits = len(h.transport.edits)
        answers = len(h.transport.answers)
        menu_labels = [*(copy[key] for key in HELP_TOPIC_KEYS), copy["back"]]
        menu_text = [copy["demo"], heading, copy["help_text"], copy["support_requests"]]

        await h.press(heading)
        assert h.text().split("\n\n") == menu_text
        assert menu_labels[-2] == privacy_label
        assert_help_keyboard(h, menu_labels)
        for key in HELP_TOPIC_KEYS:
            await h.press(copy[key])
            assert h.text().split("\n\n") == [copy["demo"], heading, copy[key], copy[f"{key}_text"]]
            assert_help_keyboard(h, [copy["back"]])
            await h.press(copy["back"])
            assert h.text().split("\n\n") == menu_text
            assert_help_keyboard(h, menu_labels)

        await h.press(copy["back"])
        assert h.text().split("\n\n") == [copy["demo"], copy["home"]]
        assert h.current().message_id == original
        assert len(h.transport.edits) == edits + 12
        assert len(h.transport.answers) == answers + 12
        assert all(edit.message_id == original for edit in h.transport.edits[edits:])
        assert all(answer.text is None for answer in h.transport.answers[answers:])
        assert len(h.transport.sends) == 1 and not h.transport.lookups
        for read in reads.values():
            read.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize("paused", [False, True], ids=["membership", "paused"])
def test_structured_help_keeps_pre_admission_back_path_and_requires_explicit_check(
    paused: bool,
) -> None:
    async def scenario() -> None:
        membership = MutableMembership(Membership.NOT_MEMBER)
        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=membership)
        copy = COPY["ru"]
        await h.start()
        origin = h.current().message_id
        if paused:
            await h.press(copy["back"])
        origin_labels = h.labels()
        membership.state = Membership.MEMBER

        await h.press(copy["help"])
        assert h.text().split("\n\n") == [
            copy["demo"],
            copy["help"],
            copy["membership_help"],
            copy["support_requests"],
        ]
        menu_labels = [*(copy[key] for key in HELP_TOPIC_KEYS), copy["back"]]
        for key in HELP_TOPIC_KEYS:
            assert_help_keyboard(h, menu_labels)
            await h.press(copy[key])
            assert_help_keyboard(h, [copy["back"]])
            await h.press(copy["back"])
        assert_help_keyboard(h, menu_labels)
        await h.press(copy["back"])
        assert h.labels() == origin_labels
        assert copy["home"] not in h.text()
        assert membership.reads == [OWNER]
        state = "membership_pause" if paused else "membership_unknown"
        assert copy[state] in h.text()

        # Help exits still require the normal explicit verification to reach home.
        await h.press(copy["membership_resume" if paused else "membership_check"])
        assert membership.reads == [OWNER, OWNER]
        assert h.text().split("\n\n") == [copy["demo"], copy["home"]]
        assert len(h.transport.sends) == 1 and h.current().message_id == origin
        assert not h.transport.lookups

    asyncio.run(scenario())


def test_structured_help_ignores_late_membership_confirmation() -> None:
    async def scenario() -> None:
        blocked = PausedAttempt()

        class DelayedMembership:
            async def read_membership(self, user_id: int, /) -> Membership:
                await blocked(user_id)
                return Membership.MEMBER

        h = Harness(onboarding=ChannelOnboarding(enabled=True), membership=DelayedMembership())
        copy = COPY["ru"]
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.start())
            await blocked.entered.wait()
            try:
                await h.press(copy["help"])
                await blocked.cancelled.wait()
                await h.press(copy["help_privacy"])
                topic = h.current()
            finally:
                blocked.release.set()
        await blocked.finished.wait()

        assert h.current() is topic and copy["help_privacy_text"] in h.text()
        await h.press(copy["back"])
        await h.press(copy["back"])
        assert copy["membership_unknown"] in h.text()
        assert copy["home"] not in h.text()
        assert len(h.transport.sends) == 1 and len(h.transport.edits) == 4

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_structured_help_rejects_stale_foreign_and_forged_topic_callbacks() -> None:
    async def scenario() -> None:
        h = Harness(max_sessions=2)
        copy = COPY["ru"]
        other = user(OWNER + 1)
        await h.start()
        await h.start(other)
        await h.press(copy["help"])
        await h.feed(h.tap(copy["help"], actor=other))
        old_topic = h.tap(copy["help_subscription"])
        await h.press(copy["help_privacy"])
        old_back = h.tap(copy["back"])
        await h.press(copy["back"])
        current, foreign = h.current(), h.current(other.id)
        edits = len(h.transport.edits)
        topic = h.tap(copy["help_usage"])

        for callback in (
            old_topic,
            old_back,
            topic.model_copy(update={"from_user": other}),
            topic.model_copy(update={"from_user": other, "message": foreign}),
            topic.model_copy(update={"message": foreign}),
            topic.model_copy(update={"data": "pv:unknown-help-topic"}),
        ):
            await h.feed(callback)
            assert h.transport.answers[-1].text == copy["stale"]
            assert h.current() is current and h.current(other.id) is foreign
            assert len(h.transport.edits) == edits

        await h.feed(topic)
        assert copy["help_usage_text"] in h.text()
        assert h.current(other.id) is foreign
        assert len(h.transport.sends) == 2 and not h.transport.lookups

    asyncio.run(scenario())


@pytest.mark.parametrize("transition", ["open_menu", "open_topic", "return_to_menu"])
def test_structured_help_recovers_from_unconfirmed_edit(transition: str) -> None:
    async def lose_response(request: EditMessageText) -> None:
        raise TelegramNetworkError(request, "synthetic response lost after applying edit")

    async def scenario() -> None:
        h = Harness()
        copy = COPY["ru"]
        await h.start()
        original = h.current().message_id
        if transition != "open_menu":
            await h.press(copy["help"])
        if transition == "return_to_menu":
            await h.press(copy["help_privacy"])
        action_keys = {"open_menu": "help", "open_topic": "help_privacy", "return_to_menu": "back"}
        old = h.tap(copy[action_keys[transition]])

        h.transport.after_edit = lose_response
        await h.feed(old)
        current = h.current()
        applied = h.tap(copy["back" if transition == "open_topic" else "help_refunds"])
        edits = len(h.transport.edits)
        for action in (old, applied):
            await h.feed(action)
            assert h.transport.answers[-1].text == copy["stale"]
            assert h.current() is current and len(h.transport.edits) == edits

        h.transport.after_edit = None
        await h.start()
        assert h.text().split("\n\n") == [copy["demo"], copy["home"]]
        assert h.current().message_id == original and len(h.transport.edits) == edits + 1
        await h.feed(applied)
        assert h.transport.answers[-1].text == copy["stale"]
        await h.press(copy["help"])
        await h.press(copy["help_refunds"])
        assert copy["help_refunds_text"] in h.text()
        assert len(h.transport.sends) == 1 and not h.transport.lookups

    asyncio.run(scenario())


def test_structured_help_concurrent_topics_use_only_the_current_keyboard() -> None:
    async def scenario() -> None:
        h = Harness()
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["help"])
        subscription = h.tap(copy["help_subscription"])
        refunds = h.tap(copy["help_refunds"])
        blocked = PausedAttempt()
        h.transport.after_edit = blocked
        edits = len(h.transport.edits)
        answers = len(h.transport.answers)
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(h.feed(subscription))
            await blocked.entered.wait()
            try:
                tasks.create_task(h.feed(refunds))
            finally:
                blocked.release.set()
        assert copy["help_subscription_text"] in h.text()
        assert len(h.transport.edits) == edits + 1
        assert [a.text for a in h.transport.answers[answers:]] == [None, copy["stale"]]
        assert len(h.transport.sends) == 1 and not h.transport.lookups

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


@pytest.mark.parametrize("idle_timeout", [None, 5.0], ids=["retained", "opt_in"])
def test_structured_help_respects_session_capacity(idle_timeout: float | None) -> None:
    async def scenario() -> None:
        clock = IdleClock()
        h = Harness(max_sessions=1, idle_timeout=idle_timeout, idle_clock=clock)
        copy = COPY["ru"]
        await h.start()
        await h.press(copy["help"])
        await h.press(copy["help_privacy"])
        topic = h.current()
        other = user(OWNER + 1)

        clock.now = 5.0
        await h.start(other)
        assert len(h.transport.sends) == 1 and h.current() is topic
        await h.press(copy["back"])
        await h.press(copy["back"])
        assert h.text().split("\n\n") == [copy["demo"], copy["home"]]

        clock.now = 10.0
        await h.start(other)
        assert len(h.transport.sends) == (1 if idle_timeout is None else 2)
        assert len(h.transport.edits) == 4 and not h.transport.lookups

    asyncio.run(scenario())


def test_structured_help_repeated_start_keeps_language_and_marketing_preference() -> None:
    async def scenario() -> None:
        h = Harness()
        await h.start_english()
        copy = COPY["en"]
        original = h.current().message_id
        await open_notifications(h, "en")
        await h.press(copy["marketing_disable"])
        await h.press(copy["back"])
        await h.press(copy["back"])
        await h.press(copy["help"])
        await h.press(copy["help_privacy"])
        old_back = h.tap(copy["back"])
        await h.start(user(language="ar"))

        assert h.text().split("\n\n") == [copy["demo"], copy["home"]]
        await h.feed(old_back)
        assert h.transport.answers[-1].text == copy["stale"]
        await open_notifications(h, "en")
        assert h.text().endswith(copy["marketing_opted_out"])
        assert h.current().message_id == original and len(h.transport.sends) == 1
        assert not h.transport.lookups

    asyncio.run(scenario())
