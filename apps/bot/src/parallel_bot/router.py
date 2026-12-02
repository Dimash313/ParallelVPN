"""Synthetic health command and optional offline navigation."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from parallel_bot.navigation import BotNavigation
from parallel_bot.screens import CALLBACK_PREFIX

HEALTH_TEXT = "ParallelVPN: synthetic development only. No VPN service is connected."


async def health(message: Message) -> None:
    await message.answer(HEALTH_TEXT)


async def is_navigation_callback(query: CallbackQuery) -> bool:
    return query.data is not None and query.data.startswith(CALLBACK_PREFIX)


def create_router(*, navigation: BotNavigation | None = None) -> Router:
    router = Router(name="synthetic-health")
    router.message.register(health, Command("health"))
    if navigation is not None:
        router.message.register(navigation.start, Command("start"))
        router.callback_query.register(navigation.callback, is_navigation_callback)
    return router
