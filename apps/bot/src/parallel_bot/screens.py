"""Localized inline keyboards and their allowed transitions."""

from dataclasses import dataclass
from enum import StrEnum
from secrets import token_urlsafe

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from parallel_bot.copy import COPY, LANGUAGE_NAMES, localize_number
from parallel_bot.fixtures import DEVICE_SLOTS, REFERRAL_LINK, TERMS, Quote, Selection

CALLBACK_PREFIX = "pv:"


class Screen(StrEnum):
    HOME = "home"
    SUBSCRIPTION = "subscription"
    TERMS = "terms"
    DEVICES = "devices"
    SUMMARY = "summary"
    PROFILE = "profile"
    LANGUAGE = "interface_language"
    REFERRAL = "referral"
    HELP = "help"
    CONNECTION = "connection"


@dataclass(frozen=True, slots=True)
class View:
    screen: Screen = Screen.HOME
    selection: Selection = Selection()
    quote: Quote | None = None
    failed: bool = False
    language_override: str | None = None


@dataclass(frozen=True, slots=True)
class Frame:
    text: str
    keyboard: InlineKeyboardMarkup
    choices: dict[str, View]


def _summary(view: View, copy: dict[str, str], language: str) -> list[str]:
    quote = view.quote
    if quote is None:
        detail = "—"
        price = traffic = detail
        note = copy["quote_failure"] if view.failed else copy["loading"]
    else:
        price = (
            localize_number(quote.price, language)
            if quote.price is not None
            else copy["unconfigured"]
        )
        traffic = (
            localize_number(quote.traffic, language)
            if quote.traffic is not None
            else copy["unconfigured"]
        )
        note = copy["sample"] if quote.price is not None or quote.traffic is not None else ""
    days = copy["days"].format(value=localize_number(view.selection.days, language))
    devices = localize_number(view.selection.devices, language)
    facts = "\n".join(
        (
            f"{copy['term']}: {days}",
            f"{copy['slots']}: {devices}",
            f"{copy['price']}: {price}",
            f"{copy['traffic']}: {traffic}",
        )
    )
    return [facts, note]


def render(view: View, language: str) -> Frame:
    copy = COPY[language]
    selection = view.selection

    def navigate(to: Screen, label: str | None = None) -> tuple[str, View]:
        return copy[label or to], View(to, selection)

    text = [copy["demo"], copy[view.screen]]
    if view.screen == Screen.HOME:
        rows = [
            [navigate(Screen.SUBSCRIPTION)],
            [navigate(Screen.PROFILE), navigate(Screen.REFERRAL)],
            [navigate(Screen.HELP), navigate(Screen.CONNECTION)],
        ]
    elif view.screen == Screen.SUBSCRIPTION:
        text.append(copy["status"])
        rows = [[navigate(Screen.TERMS, "configure")], [navigate(Screen.HOME, "back")]]
    elif view.screen == Screen.TERMS:
        rows = [
            [
                (
                    copy["days"].format(value=localize_number(days, language)),
                    View(Screen.DEVICES, Selection(days, selection.devices)),
                )
                for days in TERMS
            ]
        ]
        rows.append([navigate(Screen.SUBSCRIPTION, "back")])
    elif view.screen == Screen.DEVICES:
        buttons = [
            (
                localize_number(slots, language),
                View(Screen.SUMMARY, Selection(selection.days, slots)),
            )
            for slots in DEVICE_SLOTS
        ]
        rows = [buttons[:5], buttons[5:], [navigate(Screen.TERMS, "back")]]
    elif view.screen == Screen.SUMMARY:
        text.extend(_summary(view, copy, language))
        rows = [
            [navigate(Screen.TERMS, "change_term"), navigate(Screen.DEVICES, "change_slots")],
            [navigate(Screen.DEVICES, "back"), navigate(Screen.HOME)],
        ]
        if view.failed:
            rows.insert(0, [navigate(Screen.SUMMARY, "retry")])
    elif view.screen == Screen.PROFILE:
        text.append(copy["profile_text"])
        rows = [[navigate(Screen.LANGUAGE)], [navigate(Screen.HOME, "back")]]
    elif view.screen == Screen.LANGUAGE:
        rows = [
            [
                (name, View(Screen.PROFILE, selection, language_override=code))
                for code, name in LANGUAGE_NAMES.items()
            ],
            [navigate(Screen.PROFILE, "back")],
        ]
    else:
        text.append(copy[f"{view.screen}_text"])
        if view.screen == Screen.REFERRAL:
            text.append(f"\u2066{REFERRAL_LINK}\u2069")
        rows = [[navigate(Screen.HOME, "back")]]

    prefix = f"{CALLBACK_PREFIX}{token_urlsafe(12)}:"
    choices: dict[str, View] = {}
    keyboard: list[list[InlineKeyboardButton]] = []
    for row in rows:
        keys = []
        for label, target in row:
            data = f"{prefix}{len(choices)}"
            choices[data] = target
            keys.append(InlineKeyboardButton(text=label, callback_data=data))
        keyboard.append(keys)
    return Frame(
        "\n\n".join(filter(None, text)), InlineKeyboardMarkup(inline_keyboard=keyboard), choices
    )
