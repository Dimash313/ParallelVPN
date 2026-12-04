"""Localized inline keyboards and their allowed transitions."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from secrets import token_urlsafe

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from parallel_bot.copy import COPY, LANGUAGE_NAMES, localize_number
from parallel_bot.fixtures import DEVICE_SLOTS, REFERRAL_LINK, TERMS, Quote, Selection
from parallel_bot.onboarding import Membership
from parallel_bot.payment_history import PaymentHistory, SampleAmount
from parallel_bot.registered_devices import DevicePlatform, DeviceSnapshot
from parallel_bot.subscription import FRESH_FOR, SubscriptionSnapshot, SubscriptionStatus
from parallel_bot.trial import TrialStatus

CALLBACK_PREFIX = "pv:"


class Screen(StrEnum):
    HOME = "home"
    SUBSCRIPTION = "subscription"
    TRIAL = "trial"
    TERMS = "terms"
    DEVICES = "devices"
    REGISTERED_DEVICES = "registered_devices"
    SUMMARY = "summary"
    PROFILE = "profile"
    NOTIFICATIONS = "notifications"
    PAYMENT_HISTORY = "payment_history"
    LANGUAGE = "interface_language"
    REFERRAL = "referral"
    HELP = "help"
    CONNECTION = "connection"
    MEMBERSHIP = "membership"
    MEMBERSHIP_PAUSED = "membership_pause"


class MarketingPreference(StrEnum):
    UNSET = "unset"
    OPTED_IN = "opted_in"
    OPTED_OUT = "opted_out"


class HelpTopic(StrEnum):
    SUBSCRIPTION = "help_subscription"
    USAGE = "help_usage"
    CONNECTION = "help_connection"
    REFUNDS = "help_refunds"
    PRIVACY = "help_privacy"


@dataclass(frozen=True, slots=True)
class View:
    screen: Screen = Screen.HOME
    selection: Selection = Selection()
    quote: Quote | None = None
    failed: bool = False
    language_override: str | None = None
    membership: Membership | None = None
    back_to: Screen = Screen.HOME
    subscription: SubscriptionSnapshot | None = None
    loading: bool = False
    devices: DeviceSnapshot | None = None
    device_period_id: str | None = None
    payment_history: PaymentHistory | None = None
    trial_status: TrialStatus = TrialStatus.UNKNOWN
    subscription_present: bool = False
    marketing_preference: MarketingPreference = MarketingPreference.UNSET
    marketing_choice: MarketingPreference | None = None
    help_topic: HelpTopic | None = None


@dataclass(frozen=True, slots=True)
class Frame:
    text: str
    keyboard: InlineKeyboardMarkup
    choices: dict[str, View]
    pristine_home: bool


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


def _localized_utc(value: datetime, copy: dict[str, str], language: str) -> str:
    text = copy["utc_date"].format(
        day=f"{value.day:02d}",
        month=f"{value.month:02d}",
        year=f"{value.year:04d}",
        hour=f"{value.hour:02d}",
        minute=f"{value.minute:02d}",
    )
    return _localized_value(text, language)


def _localized_value(text: str, language: str) -> str:
    localized = localize_number(text, language)
    return f"\u2066{localized}\u2069" if language == "ar" else localized


def _sample_amount(amount: SampleAmount, language: str) -> str:
    whole, fraction = divmod(amount.minor_units, 10**amount.exponent)
    number = str(whole)
    if amount.exponent:
        separator = "," if language == "ru" else "."
        number = f"{whole}{separator}{fraction:0{amount.exponent}d}"
    return _localized_value(f"{number} {amount.currency.value}", language)


def _payment_history(view: View, copy: dict[str, str], language: str) -> list[str]:
    if view.loading:
        return [copy["payments_loading"]]
    if view.failed:
        return [copy["payments_unavailable"]]
    records = view.payment_history.records if view.payment_history is not None else None
    if records is None:
        return [copy["payments_unknown"]]
    if not records:
        return [copy["payments_empty"]]

    rows = []
    for record in sorted(records, key=lambda record: record.recorded_at, reverse=True):
        status = copy[f"payment_{record.status}"]
        date = _localized_utc(record.recorded_at, copy, language)
        amount = (
            copy["payment_sample_amount"].format(
                amount=_sample_amount(record.sample_amount, language)
            )
            if record.sample_amount is not None
            else copy["payment_amount_unknown"]
        )
        rows.append(f"{date} · {status}\n{amount}")
    return rows


def _traffic(value: int, language: str) -> str:
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB")
    power = min(max(value.bit_length() - 1, 0) // 10, len(units) - 1)
    scale = 1024**power
    whole, fraction = divmod((100 * value + scale // 2) // scale, 100)
    number = f"{whole}.{fraction:02d}".rstrip("0").rstrip(".") if fraction else str(whole)
    if language == "ru":
        number = number.replace(".", ",")
    return _localized_value(f"{number} {units[power]}", language)


def _subscription(view: View, copy: dict[str, str], language: str) -> list[str]:
    if view.loading:
        return [copy["subscription_loading"]]
    if view.failed:
        return [copy["subscription_failure"]]

    snapshot = view.subscription
    status = snapshot.status if snapshot is not None else SubscriptionStatus.UNKNOWN
    facts = [f"{copy['status']}: {copy[f'subscription_{status}']}"]
    if status is SubscriptionStatus.NONE:
        return facts
    end = snapshot.expires_at if snapshot is not None else None
    quota = snapshot.quota_bytes if snapshot is not None else None
    usage = snapshot.usage if snapshot is not None else None
    used = usage.used_bytes if usage is not None else None
    remaining = max(0, quota - used) if quota is not None and used is not None else None
    expiry = _localized_utc(end, copy, language) if end is not None else "—"
    facts.append(f"{copy['expiry']}: {expiry}")
    facts.extend(
        f"{copy[label]}: {_traffic(value, language) if value is not None else '—'}"
        for label, value in (
            ("traffic", quota),
            ("used_traffic", used),
            ("remaining_traffic", remaining),
        )
    )
    if usage is not None and snapshot is not None:
        stale = snapshot.as_of - usage.observed_at >= FRESH_FOR
        freshness = copy["measurement_stale" if stale else "measurement_fresh"]
        observed = _localized_utc(usage.observed_at, copy, language)
        facts.append(f"{copy['measured_at']}: {observed} · {freshness}")
    return ["\n".join(facts)]


def _registered_devices(view: View, copy: dict[str, str], language: str) -> list[str]:
    if view.loading:
        return [copy["devices_loading"]]
    if view.failed:
        return [copy["devices_unavailable"]]

    snapshot = view.devices
    capacity = snapshot.capacity if snapshot is not None else None
    occupied = snapshot.occupied if snapshot is not None else None
    available = capacity - occupied if capacity is not None and occupied is not None else None
    slots = "\n".join(
        f"{copy[label]}: {localize_number(value, language) if value is not None else '—'}"
        for label, value in (
            ("device_capacity", capacity),
            ("device_occupied", occupied),
            ("device_available", available),
        )
    )
    if snapshot is None or snapshot.inventory is None:
        return [slots, copy["devices_unknown"]]

    inventory = snapshot.inventory
    observed = inventory.observed_at
    if observed is None:
        measurement = copy["measurement_unknown"]
    else:
        stale = snapshot.as_of - observed >= FRESH_FOR
        freshness = copy["measurement_stale" if stale else "measurement_fresh"]
        measurement = (
            f"{copy['measured_at']}: {_localized_utc(observed, copy, language)} · {freshness}"
        )
    entries = []
    for index, device in enumerate(inventory.entries, start=1):
        platform = (
            copy["device_platform_unknown"]
            if device.platform is DevicePlatform.UNKNOWN
            else _localized_value(device.platform.value, language)
        )
        line = copy["device_entry"].format(
            number=localize_number(index, language), platform=platform
        )
        if device.registered_at is not None:
            date = _localized_utc(device.registered_at, copy, language)
            line = f"{line} · {copy['device_registered_at']}: {date}"
        entries.append(line)
    return [slots, measurement, "\n".join(entries) if entries else copy["devices_empty"]]


def render(
    view: View, language: str, *, channel_url: str, session_generation: int | None = None
) -> Frame:
    copy = COPY[language]
    selection = view.selection

    def navigate(to: Screen, label: str | None = None) -> tuple[str, View]:
        return copy[label or to], View(to, selection)

    text = [copy["demo"], copy[view.screen]]
    rows: list[list[tuple[str, View | str]]]
    if view.screen == Screen.HOME:
        rows = [
            [navigate(Screen.SUBSCRIPTION)],
            [navigate(Screen.PROFILE), navigate(Screen.REFERRAL)],
            [navigate(Screen.HELP), navigate(Screen.CONNECTION)],
        ]
    elif view.screen == Screen.SUBSCRIPTION:
        text.extend(_subscription(view, copy, language))
        rows = [[navigate(Screen.TERMS, "configure")], [navigate(Screen.HOME, "back")]]
        subscription = view.subscription
        if not view.loading and (
            subscription is None or subscription.status is not SubscriptionStatus.NONE
        ):
            period = subscription.period_id if subscription is not None else None
            rows.insert(
                1,
                [
                    (
                        copy["registered_devices"],
                        View(Screen.REGISTERED_DEVICES, selection, device_period_id=period),
                    )
                ],
            )
        if view.failed:
            rows.insert(0, [navigate(Screen.SUBSCRIPTION, "subscription_retry")])
        if not view.loading:
            subscription_present = subscription is not None and (
                subscription.period_id is not None
                or subscription.status
                in (
                    SubscriptionStatus.ACTIVE,
                    SubscriptionStatus.EXHAUSTED,
                    SubscriptionStatus.EXPIRED,
                    SubscriptionStatus.HELD,
                )
            )
            rows.insert(
                -1,
                [
                    (
                        copy["trial"],
                        View(Screen.TRIAL, selection, subscription_present=subscription_present),
                    )
                ],
            )
    elif view.screen == Screen.TRIAL:
        if view.loading:
            text.append(copy["trial_loading"])
        elif view.failed:
            text.append(copy["trial_unavailable"])
        else:
            text.append(copy[f"trial_{view.trial_status}"])
        rows = [[navigate(Screen.SUBSCRIPTION, "back")]]
        if view.failed:
            retry = View(Screen.TRIAL, selection, subscription_present=view.subscription_present)
            rows.insert(0, [(copy["trial_retry"], retry)])
    elif view.screen == Screen.REGISTERED_DEVICES:
        text.extend(_registered_devices(view, copy, language))
        rows = [[navigate(Screen.SUBSCRIPTION, "back")]]
        if view.failed:
            retry = View(
                Screen.REGISTERED_DEVICES, selection, device_period_id=view.device_period_id
            )
            rows.insert(0, [(copy["devices_retry"], retry)])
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
        buttons: list[tuple[str, View | str]] = [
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
        rows = [
            [navigate(Screen.LANGUAGE)],
            [navigate(Screen.PAYMENT_HISTORY)],
            [navigate(Screen.NOTIFICATIONS)],
            [navigate(Screen.HOME, "back")],
        ]
    elif view.screen == Screen.NOTIFICATIONS:
        text.extend((copy["service_notices"], copy["marketing_notices"], copy["marketing_demo"]))
        rows = []
        if view.loading:
            text.append(copy["marketing_updating"])
        else:
            text.append(copy[f"marketing_{view.marketing_preference}"])
            rows = [
                [(copy[label], View(Screen.NOTIFICATIONS, selection, marketing_choice=choice))]
                for label, choice in (
                    ("marketing_enable", MarketingPreference.OPTED_IN),
                    ("marketing_disable", MarketingPreference.OPTED_OUT),
                )
            ]
        rows.append([navigate(Screen.PROFILE, "back")])
    elif view.screen == Screen.PAYMENT_HISTORY:
        text.extend(_payment_history(view, copy, language))
        rows = [[navigate(Screen.PROFILE, "back")]]
        if view.failed:
            rows.insert(0, [navigate(Screen.PAYMENT_HISTORY, "payments_retry")])
    elif view.screen == Screen.LANGUAGE:
        rows = [
            [
                (name, View(Screen.PROFILE, selection, language_override=code))
                for code, name in LANGUAGE_NAMES.items()
            ],
            [navigate(Screen.PROFILE, "back")],
        ]
    elif view.screen == Screen.MEMBERSHIP:
        state = view.membership
        text.extend((copy["membership_intro"], copy[f"membership_{state or 'checking'}"]))
        rows = [[(copy["membership_join"], channel_url)]]
        if state is not None:
            rows.append([navigate(Screen.MEMBERSHIP, "membership_check")])
        rows.append(
            [
                (copy["help"], View(Screen.HELP, back_to=Screen.MEMBERSHIP)),
                navigate(Screen.MEMBERSHIP_PAUSED, "back"),
            ]
        )
    elif view.screen == Screen.MEMBERSHIP_PAUSED:
        rows = [
            [navigate(Screen.MEMBERSHIP, "membership_resume")],
            [(copy["help"], View(Screen.HELP, back_to=Screen.MEMBERSHIP_PAUSED))],
        ]
    elif view.screen == Screen.HELP:
        if view.help_topic is None:
            help_text = "help_text" if view.back_to == Screen.HOME else "membership_help"
            text.extend((copy[help_text], copy["support_requests"]))
            rows = [[(copy[topic], replace(view, help_topic=topic))] for topic in HelpTopic]
            back = View(
                view.back_to,
                selection,
                membership=Membership.UNKNOWN if view.back_to == Screen.MEMBERSHIP else None,
            )
        else:
            text.extend((copy[view.help_topic], copy[f"{view.help_topic}_text"]))
            rows = []
            back = replace(view, help_topic=None)
        rows.append([(copy["back"], back)])
    else:
        text.append(copy[f"{view.screen}_text"])
        if view.screen == Screen.REFERRAL:
            text.append(f"\u2066{REFERRAL_LINK}\u2069")
        rows = [[navigate(Screen.HOME, "back")]]

    prefix = f"{CALLBACK_PREFIX}{token_urlsafe(12)}:"
    if session_generation is not None:
        prefix += f"{session_generation:x}:"
    choices: dict[str, View] = {}
    keyboard: list[list[InlineKeyboardButton]] = []
    for row in rows:
        keys = []
        for label, target in row:
            if isinstance(target, str):
                keys.append(InlineKeyboardButton(text=label, url=target))
                continue
            data = f"{prefix}{len(choices)}"
            choices[data] = target
            keys.append(InlineKeyboardButton(text=label, callback_data=data))
        keyboard.append(keys)
    return Frame(
        "\n\n".join(filter(None, text)),
        InlineKeyboardMarkup(inline_keyboard=keyboard),
        choices,
        pristine_home=view == View(),
    )
