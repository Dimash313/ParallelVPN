"""Route synthetic updates through aiogram with a recording offline transport."""

import asyncio
from datetime import UTC, datetime
from itertools import count
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from parallel_bot.copy import COPY
from parallel_bot.delivery import DeliveryUnconfirmed, ReplacementUnresolved
from parallel_bot.fixtures import FixtureSource, Quote, QuoteSource, QuoteUnavailable, Selection
from parallel_bot.navigation import BotNavigation
from parallel_bot.router import create_router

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

    async def send(self, request: SendMessage, /) -> Message:
        self.sends.append(request)
        assert isinstance(request.chat_id, int)
        chat_id = request.chat_id + 1 if self.wrong_chat else request.chat_id
        sent = message(
            next(self.ids), chat_id, text=request.text, reply_markup=request.reply_markup
        )
        self.messages[chat_id] = sent
        return sent

    async def edit(self, request: EditMessageText, /) -> Message:
        self.edits.append(request)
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
        return changed

    async def answer(self, request: AnswerCallbackQuery, /) -> None:
        self.answers.append(request)


class Harness:
    def __init__(self, source: QuoteSource | None = None) -> None:
        self.transport = FakeTransport()
        self.bot = Mock(spec=Bot, id=500)
        self.bot.usernames = AsyncMock(return_value=["synthetic_bot"])
        self.dispatcher = Dispatcher(disable_fsm=True)
        self.dispatcher.include_router(
            create_router(navigation=BotNavigation(self.transport, source))
        )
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
        assert h.labels() == [["Язык интерфейса"], ["Назад"]]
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
        with pytest.raises(DeliveryUnconfirmed):
            await h.start()
        with pytest.raises(ReplacementUnresolved):
            await h.start()
        assert len(h.transport.sends) == 1

    asyncio.run(scenario())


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
            self.finish = asyncio.Event()

        async def read_quote(self, selection: Selection, /) -> Quote:
            if selection.devices == 1:
                self.waiting.set()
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
