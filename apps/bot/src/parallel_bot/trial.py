"""Read-only trial status from an injected offline fixture."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol

from parallel_bot.subscription import FRESH_FOR, is_utc


class TrialStatus(StrEnum):
    UNKNOWN = "unknown"
    PENDING = "pending"
    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"


@dataclass(frozen=True, slots=True)
class TrialSnapshot:
    chat_id: int
    as_of: datetime
    status: TrialStatus = TrialStatus.UNKNOWN
    checked_at: datetime | None = None


class TrialSource(Protocol):
    async def read_trial(self, chat_id: int, /) -> TrialSnapshot: ...


def valid_trial(snapshot: TrialSnapshot, chat_id: int, *, subscription_present: bool) -> bool:
    if (
        type(snapshot.chat_id) is not int
        or snapshot.chat_id != chat_id
        or not is_utc(snapshot.as_of)
        or not isinstance(snapshot.status, TrialStatus)
    ):
        return False

    status, checked_at = snapshot.status, snapshot.checked_at
    if status in (TrialStatus.UNKNOWN, TrialStatus.PENDING):
        return checked_at is None
    if status is TrialStatus.ELIGIBLE and subscription_present:
        return False
    return (
        checked_at is not None
        and is_utc(checked_at)
        and timedelta(0) <= snapshot.as_of - checked_at < FRESH_FOR
    )
