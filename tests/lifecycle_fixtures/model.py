"""Test-only model of selected P-LIFE v0.3 outcomes. All inputs are synthetic."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum

FRESHNESS = timedelta(minutes=5)
FUTURE_SKEW = timedelta(seconds=30)
MAX_BYTES = 2**63 - 1


class State(StrEnum):
    REVOKED = "revoked"
    SUSPENDED = "suspended"
    PENDING = "pending"
    EXPIRED = "expired"
    EXHAUSTED = "exhausted"
    ACTIVE = "active"


class Freshness(StrEnum):
    UNKNOWN = "unknown"
    STALE = "stale"
    FRESH = "fresh"


@dataclass(frozen=True)
class Terms:
    period_id: str
    days: int
    limit: int
    slots: int

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 0 <= self.limit <= MAX_BYTES:
            raise ValueError("invalid fixture quota")
        if self.days not in (30, 90, 180, 360) or not 1 <= self.slots <= 10:
            raise ValueError("invalid fixture term or slot count")


@dataclass(frozen=True)
class Period:
    terms: Terms
    start: datetime

    @property
    def end(self) -> datetime:
        return self.start + timedelta(days=self.terms.days)


@dataclass(frozen=True)
class Successor:
    terms: Terms
    acquired_at: datetime
    verified_at: datetime | None = None


@dataclass(frozen=True)
class Grant:
    predecessor: Period
    successor: Successor | None = None
    held: bool = False
    revoked: bool = False


@dataclass(frozen=True)
class Authority:
    """Outcome injected at the final check, after the assumed serialization boundary."""

    authorized: bool = True
    blocked: bool = False

    @property
    def admits(self) -> bool:
        return self.authorized and not self.blocked


@dataclass(frozen=True)
class Usage:
    period_id: str
    observed_at: datetime
    used: int


@dataclass(frozen=True)
class Devices:
    registered: int
    reserved: int = 0

    def __post_init__(self) -> None:
        if any(type(count) is not int or count < 0 for count in (self.registered, self.reserved)):
            raise ValueError("invalid fixture device count")

    @property
    def occupied(self) -> int:
        return self.registered + self.reserved


@dataclass(frozen=True)
class Decision:
    underlying: State
    state: State
    period: Period | None
    freshness: Freshness = Freshness.UNKNOWN
    remaining: int | None = None
    access: bool = False
    new_registration: bool = False


def book(grant: Grant, terms: Terms, now: datetime, authority: Authority) -> Grant | None:
    """Attempt to acquire the sole successor using an already-verified fixture command."""
    if (
        grant.revoked
        or grant.held
        or grant.successor is not None
        or not authority.admits
        or terms.period_id == grant.predecessor.terms.period_id
        or now < grant.predecessor.start
    ):
        return None
    return replace(grant, successor=Successor(terms, now))


def verify_activation(grant: Grant, period_id: str, now: datetime, authority: Authority) -> Grant:
    """Record the trusted verification instant, independently of any report timestamp."""
    successor = grant.successor
    if (
        grant.revoked
        or not authority.admits
        or successor is None
        or successor.terms.period_id != period_id
        or successor.verified_at is not None
        or now < successor.acquired_at
    ):
        return grant
    return replace(grant, successor=replace(successor, verified_at=now))


def _term(grant: Grant, now: datetime) -> tuple[State, Period | None]:
    predecessor = grant.predecessor
    if now < predecessor.start:
        return State.PENDING, None
    if now < predecessor.end:
        return State.ACTIVE, predecessor
    successor = grant.successor
    if successor is None or now < successor.acquired_at:
        return State.EXPIRED, None
    if successor.verified_at is None or now < successor.verified_at:
        return State.PENDING, None
    period = Period(successor.terms, max(predecessor.end, successor.verified_at))
    if now < period.end:
        return State.ACTIVE, period
    return State.EXPIRED, None


def _quota(period: Period, observe: Usage | None, now: datetime) -> tuple[Freshness, int | None]:
    if (
        observe is None
        or observe.period_id != period.terms.period_id
        or not period.start <= observe.observed_at <= now + FUTURE_SKEW
        or observe.observed_at >= period.end
        or type(observe.used) is not int
        or not 0 <= observe.used <= MAX_BYTES
    ):
        return Freshness.UNKNOWN, None
    freshness = Freshness.STALE if now - observe.observed_at >= FRESHNESS else Freshness.FRESH
    return freshness, max(0, period.terms.limit - observe.used)


def check(
    grant: Grant,
    now: datetime,
    authority: Authority,
    *,
    usage: Usage | None = None,
    devices: Devices | None = None,
) -> Decision:
    """Evaluate the current window and independent admission gates at fixture UTC."""
    if grant.revoked:
        return Decision(State.REVOKED, State.REVOKED, None)
    underlying, period = _term(grant, now)
    if period is None:
        return Decision(underlying, State.SUSPENDED if grant.held else underlying, None)
    freshness, remaining = _quota(period, usage, now)
    if period.terms.limit == 0 or remaining == 0:
        underlying = State.EXHAUSTED
    state = State.SUSPENDED if grant.held else underlying
    if devices is None:
        return Decision(underlying, state, period, freshness, remaining)
    admit = (
        state is State.ACTIVE
        and authority.admits
        and freshness is Freshness.FRESH
        and remaining is not None
        and remaining > 0
    )
    return Decision(
        underlying,
        state,
        period,
        freshness,
        remaining,
        admit and devices.occupied <= period.terms.slots,
        admit and devices.occupied < period.terms.slots,
    )


def release(grant: Grant, *, authorized: bool) -> Grant:
    """Clear only the hold. The caller evaluates access again with current evidence."""
    return replace(grant, held=False) if authorized and not grant.revoked else grant


def hold(grant: Grant, *, authorized: bool) -> Grant:
    return replace(grant, held=True) if authorized and not grant.revoked else grant


def revoke(grant: Grant, *, authorized: bool) -> Grant:
    return replace(grant, revoked=True) if authorized else grant
