"""Read-only subscription facts for the injected offline bot."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Protocol

MAX_BYTES = 2**63 - 1
FRESH_FOR = timedelta(minutes=5)
FUTURE_SKEW = timedelta(seconds=30)


class SubscriptionStatus(StrEnum):
    UNKNOWN = "unknown"
    NONE = "none"
    ACTIVE = "active"
    EXPIRED = "expired"
    EXHAUSTED = "exhausted"
    HELD = "held"
    DEGRADED = "degraded"


@dataclass(frozen=True, slots=True)
class UsageMeasurement:
    period_id: str
    observed_at: datetime
    used_bytes: int


@dataclass(frozen=True, slots=True)
class SubscriptionSnapshot:
    chat_id: int
    as_of: datetime
    status: SubscriptionStatus = SubscriptionStatus.UNKNOWN
    period_id: str | None = None
    expires_at: datetime | None = None
    quota_bytes: int | None = None
    usage: UsageMeasurement | None = None


class SubscriptionSource(Protocol):
    async def read_subscription(self, chat_id: int, /) -> SubscriptionSnapshot: ...


def _is_utc(value: object) -> bool:
    return isinstance(value, datetime) and value.tzinfo is UTC


def _valid_bytes(value: object) -> bool:
    return type(value) is int and 0 <= value <= MAX_BYTES


def valid_subscription(snapshot: SubscriptionSnapshot, chat_id: int) -> bool:
    if (
        type(snapshot.chat_id) is not int
        or snapshot.chat_id != chat_id
        or not _is_utc(snapshot.as_of)
        or not isinstance(snapshot.status, SubscriptionStatus)
    ):
        return False

    period, end, quota, usage = (
        snapshot.period_id,
        snapshot.expires_at,
        snapshot.quota_bytes,
        snapshot.usage,
    )
    if period is None:
        return end is None and quota is None and usage is None
    if snapshot.status is SubscriptionStatus.NONE or not (type(period) is str and period.strip()):
        return False
    if quota is not None and not _valid_bytes(quota):
        return False
    if end is not None:
        if not _is_utc(end):
            return False
        if snapshot.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.EXHAUSTED):
            if snapshot.as_of >= end:
                return False
        if snapshot.status is SubscriptionStatus.EXPIRED and snapshot.as_of < end:
            return False
    if usage is not None and (
        not isinstance(usage, UsageMeasurement)
        or type(usage.period_id) is not str
        or usage.period_id != period
        or not _is_utc(usage.observed_at)
        or usage.observed_at - snapshot.as_of > FUTURE_SKEW
        or (end is not None and usage.observed_at >= end)
        or not _valid_bytes(usage.used_bytes)
    ):
        return False

    if snapshot.status is SubscriptionStatus.ACTIVE:
        return quota != 0 and (usage is None or quota is None or usage.used_bytes < quota)
    if snapshot.status is SubscriptionStatus.EXHAUSTED and quota is not None and usage is not None:
        return usage.used_bytes >= quota
    return True
