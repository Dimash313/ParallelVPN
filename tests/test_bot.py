import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, patch

import pytest
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Chat, Message
from parallel_bot.router import HEALTH_TEXT, create_router, health


def synthetic_message(text: str) -> Message:
    return Message(
        message_id=1,
        date=datetime(2026, 1, 1, tzinfo=UTC),
        chat=Chat(id=1, type="private"),
        text=text,
    )


def test_router_can_be_registered_independently() -> None:
    dispatcher = Dispatcher()
    router = create_router()
    dispatcher.include_router(router)
    assert len(router.message.handlers) == 1
    assert router.message.handlers[0].callback is health
    assert create_router() is not router


def test_health_uses_mocked_reply_without_telegram_transport() -> None:
    with patch.object(Message, "answer", new_callable=AsyncMock) as answer:
        asyncio.run(health(synthetic_message("/health")))
    answer.assert_awaited_once_with(HEALTH_TEXT)


def test_reply_failure_is_not_reported_as_success() -> None:
    with patch.object(Message, "answer", new_callable=AsyncMock, side_effect=RuntimeError):
        with pytest.raises(RuntimeError):
            asyncio.run(health(synthetic_message("/health")))


def test_health_filter_rejects_unrelated_commands() -> None:
    command_filter = create_router().message.handlers[0].filters
    assert command_filter is not None
    command = command_filter[0].callback
    assert isinstance(command, Command)
    # A mock Bot supplies synthetic usernames; no credentials or transport exist.
    bot = Mock(spec=Bot)
    bot.usernames = AsyncMock(return_value=["synthetic_bot"])
    assert isinstance(asyncio.run(command(synthetic_message("/health"), bot)), dict)
    for text in ["ordinary text", "/start", "/health@another_bot"]:
        assert asyncio.run(command(synthetic_message(text), bot)) is False
