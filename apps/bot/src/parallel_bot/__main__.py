"""Validate router registration without Telegram credentials or network calls."""

import argparse
import json

from aiogram import Dispatcher

from parallel_bot.router import create_router


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    dispatcher = Dispatcher()
    dispatcher.include_router(create_router())
    print(json.dumps({"component": "bot", "mode": "synthetic", "status": "ok"}))


if __name__ == "__main__":
    main()
