"""Synthetic health command only; account flows require approved contracts."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

HEALTH_TEXT = "ParallelVPN: synthetic development only. No VPN service is connected."


async def health(message: Message) -> None:
    await message.answer(HEALTH_TEXT)


def create_router() -> Router:
    router = Router(name="synthetic-health")
    router.message.register(health, Command("health"))
    return router
