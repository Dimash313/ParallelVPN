"""Standalone assertions on the in-memory lifecycle model."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from .model import (
    MAX_BYTES,
    Authority,
    Devices,
    Freshness,
    Grant,
    Period,
    State,
    Terms,
    Usage,
    book,
    check,
    hold,
    release,
    revoke,
    verify_activation,
)

START = datetime(2032, 2, 15, 20, tzinfo=UTC)
TICK = timedelta(microseconds=1)
BEFORE = timedelta(days=1)
OLD = Period(Terms("fixture-p1", days=30, limit=1024, slots=3), START)
END = OLD.end
NEW = Terms("fixture-p2", days=90, limit=1600, slots=2)
AFTER = END + timedelta(hours=2)
ALLOW = Authority()
BLOCKED = Authority(blocked=True)
NO_AUTH = Authority(authorized=False)


def booked(at: datetime = END - BEFORE) -> Grant:
    grant = book(Grant(OLD), NEW, at, ALLOW)
    assert grant is not None
    return grant


def measured(grant: Grant, now: datetime, *, used: int = 0, authority: Authority = ALLOW) -> bool:
    current = check(grant, now, authority)
    assert current.period is not None
    return check(
        grant,
        now,
        authority,
        usage=Usage(current.period.terms.period_id, now, used),
        devices=Devices(1),
    ).access


@pytest.mark.parametrize(
    ("delta", "expected"),
    [(-TICK, State.ACTIVE), (timedelta(), State.EXPIRED), (TICK, State.EXPIRED)],
)
def test_predecessor_window_is_half_open(delta: timedelta, expected: State) -> None:
    now = END + delta
    result = check(
        Grant(OLD), now, ALLOW, usage=Usage(OLD.terms.period_id, END - TICK, 0), devices=Devices(1)
    )
    assert result.state is expected
    assert result.access is (expected is State.ACTIVE)
    assert result.period == (OLD if expected is State.ACTIVE else None)


@pytest.mark.parametrize("days", [30, 90, 180, 360])
def test_end_uses_elapsed_utc_days_across_calendar_changes(days: int) -> None:
    period = Period(replace(OLD.terms, days=days), START)
    assert period.end.tzinfo is UTC
    assert (period.end - START).total_seconds() == days * 86_400


@pytest.mark.parametrize("used", [400, 1024])
def test_one_successor_keeps_unexpired_terms_and_uses_its_own_limits(used: int) -> None:
    grant = verify_activation(booked(), NEW.period_id, END - TICK, ALLOW)
    assert book(grant, replace(NEW, period_id="fixture-p3"), END - TICK, ALLOW) is None
    before = check(
        grant,
        END - TICK,
        ALLOW,
        usage=Usage(OLD.terms.period_id, END - TICK, used),
        devices=Devices(2),
    )
    assert before.period is OLD and before.remaining == 1024 - used
    assert before.state is (State.EXHAUSTED if used == 1024 else State.ACTIVE)
    result = check(
        grant, END, ALLOW, usage=Usage(OLD.terms.period_id, END - TICK, used), devices=Devices(2)
    )
    assert result.period == Period(NEW, END)
    assert result.freshness is Freshness.UNKNOWN and result.remaining is None
    assert not result.access
    assert measured(grant, END, used=0)
    assert check(grant, END, ALLOW, usage=Usage(NEW.period_id, END, 0)).remaining == 1600


@pytest.mark.parametrize("verified_at", [END - TICK, END])
def test_ready_booked_cutover_runs_once_during_hold(verified_at: datetime) -> None:
    grant = hold(booked(), authorized=True)
    grant = verify_activation(grant, NEW.period_id, verified_at, ALLOW)
    before = check(grant, END - TICK, ALLOW)
    assert before.state is State.SUSPENDED and before.period is OLD
    replay = verify_activation(grant, NEW.period_id, AFTER, ALLOW)
    assert replay is grant
    for now in (END, END + TICK, AFTER):
        result = check(replay, now, ALLOW, usage=Usage(NEW.period_id, now, 0), devices=Devices(1))
        assert result.state is State.SUSPENDED and result.underlying is State.ACTIVE
        assert result.period == Period(NEW, END)
        assert not result.access


@pytest.mark.parametrize("held", [False, True])
def test_missing_verification_is_pending_and_late_verification_does_not_backdate(
    held: bool,
) -> None:
    grant = hold(booked(), authorized=held)
    assert verify_activation(grant, "foreign-period", END, ALLOW) is grant
    for now in (END, AFTER - TICK):
        result = check(grant, now, ALLOW)
        assert result.underlying is State.PENDING and result.period is None
        assert result.state is (State.SUSPENDED if held else State.PENDING)
        assert not result.access
    verified = verify_activation(grant, NEW.period_id, AFTER, ALLOW)
    assert check(verified, END, ALLOW).underlying is State.PENDING
    assert check(verified, AFTER, ALLOW).period == Period(NEW, AFTER)
    assert measured(verified, AFTER) is not held


@pytest.mark.parametrize("at", [END, AFTER])
def test_acquisition_after_expiry_uses_verified_start(at: datetime) -> None:
    assert check(Grant(OLD), at, ALLOW).state is State.EXPIRED
    grant = booked(at)
    assert check(grant, at, ALLOW).state is State.PENDING
    activated = verify_activation(grant, NEW.period_id, at + TICK, ALLOW)
    assert check(activated, at + TICK, ALLOW).period == Period(NEW, at + TICK)
    assert measured(activated, at + TICK)


@pytest.mark.parametrize(
    ("used", "remaining", "expected"),
    [
        (0, 1024, State.ACTIVE),
        (1023, 1, State.ACTIVE),
        (1024, 0, State.EXHAUSTED),
        (1025, 0, State.EXHAUSTED),
    ],
)
def test_quota_admission_uses_exact_bytes(used: int, remaining: int, expected: State) -> None:
    result = check(
        Grant(OLD),
        END - TICK,
        ALLOW,
        usage=Usage(OLD.terms.period_id, END - TICK, used),
        devices=Devices(1),
    )
    assert result.freshness is Freshness.FRESH
    assert result.state is expected and result.remaining == remaining
    assert result.access is (remaining > 0)


def test_zero_limit_is_exhausted_even_before_baseline() -> None:
    grant = Grant(Period(replace(OLD.terms, limit=0), START))
    result = check(grant, END - TICK, ALLOW, devices=Devices(1))
    assert result.state is State.EXHAUSTED
    assert result.remaining is None and not result.access


@pytest.mark.parametrize(
    ("age", "used", "freshness", "state", "access"),
    [
        (timedelta(minutes=5) - TICK, 1, Freshness.FRESH, State.ACTIVE, True),
        (timedelta(minutes=5), 1, Freshness.STALE, State.ACTIVE, False),
        (timedelta(minutes=6), 1024, Freshness.STALE, State.EXHAUSTED, False),
        (-timedelta(seconds=30), 0, Freshness.FRESH, State.ACTIVE, True),
        (-timedelta(seconds=30) - TICK, 0, Freshness.UNKNOWN, State.ACTIVE, False),
    ],
)
def test_freshness_boundaries_and_historical_exhaustion(
    age: timedelta, used: int, freshness: Freshness, state: State, access: bool
) -> None:
    now = START + BEFORE
    result = check(
        Grant(OLD),
        now,
        ALLOW,
        usage=Usage(OLD.terms.period_id, now - age, used),
        devices=Devices(1),
    )
    assert result.freshness is freshness and result.state is state and result.access is access


def test_large_byte_values_are_exact() -> None:
    grant = Grant(Period(replace(OLD.terms, limit=MAX_BYTES), START))
    result = check(
        grant,
        START,
        ALLOW,
        usage=Usage(OLD.terms.period_id, START, MAX_BYTES - 1),
        devices=Devices(1),
    )
    assert result.remaining == 1 and result.access


@pytest.mark.parametrize("used", [-1, MAX_BYTES + 1])
def test_out_of_range_evidence_does_not_admit_access(used: int) -> None:
    result = check(
        Grant(OLD), START, ALLOW, usage=Usage(OLD.terms.period_id, START, used), devices=Devices(1)
    )
    assert result.freshness is Freshness.UNKNOWN and result.remaining is None
    assert not result.access and not result.new_registration


def test_a_lower_cap_applies_at_cutover_without_freeing_unverified_slots() -> None:
    grant = verify_activation(booked(), NEW.period_id, END, ALLOW)
    before = check(
        grant,
        END - TICK,
        ALLOW,
        usage=Usage(OLD.terms.period_id, END - TICK, 0),
        devices=Devices(2),
    )
    assert before.access and before.new_registration
    for devices in (None, Devices(3), Devices(2, reserved=1)):
        after = check(grant, END, ALLOW, usage=Usage(NEW.period_id, END, 0), devices=devices)
        assert not after.access and not after.new_registration
    full = check(grant, END, ALLOW, usage=Usage(NEW.period_id, END, 0), devices=Devices(1, 1))
    assert full.access and not full.new_registration
    retained = check(grant, END, ALLOW, usage=Usage(NEW.period_id, END, 0), devices=Devices(1))
    assert retained.access and retained.new_registration


@pytest.mark.parametrize("authority", [BLOCKED, NO_AUTH])
def test_account_gates_deny_new_access_and_acquisition(authority: Authority) -> None:
    now = END - TICK
    assert not measured(Grant(OLD), now, authority=authority)
    assert book(Grant(OLD), NEW, now, authority) is None
    grant = booked()
    assert verify_activation(grant, NEW.period_id, END, authority) is grant
    assert check(grant, END, authority).state is State.PENDING


def test_release_keeps_period_and_rechecks_current_gates() -> None:
    held = hold(verify_activation(booked(), NEW.period_id, END, ALLOW), authorized=True)
    assert release(held, authorized=False) is held
    released = release(held, authorized=True)
    assert released.successor == held.successor and released.predecessor == held.predecessor
    assert measured(released, END - TICK)
    assert check(released, END, ALLOW).period == Period(NEW, END)
    assert not check(released, END, ALLOW).access
    assert not measured(released, END, used=NEW.limit)
    assert not measured(released, END, authority=BLOCKED)
    assert measured(released, END)
    assert check(released, Period(NEW, END).end, ALLOW).state is State.EXPIRED
    assert (
        check(release(hold(booked(), authorized=True), authorized=True), END, ALLOW).state
        is State.PENDING
    )
    assert (
        check(release(hold(Grant(OLD), authorized=True), authorized=True), END, ALLOW).state
        is State.EXPIRED
    )


def test_hold_before_acquisition_blocks_the_successor_without_changing_the_term() -> None:
    grant = Grant(OLD)
    assert hold(grant, authorized=False) is grant
    held = hold(grant, authorized=True)
    assert book(held, NEW, END - TICK, ALLOW) is None
    result = check(held, END - TICK, ALLOW)
    assert result.period is OLD and result.state is State.SUSPENDED
    assert not result.access


@pytest.mark.parametrize("already_verified", [False, True])
def test_terminal_revoke_precedes_hold_and_blocks_late_successor(already_verified: bool) -> None:
    grant = hold(booked(), authorized=True)
    if already_verified:
        grant = verify_activation(grant, NEW.period_id, END - TICK, ALLOW)
    assert revoke(grant, authorized=False) is grant
    revoked = revoke(grant, authorized=True)
    assert release(revoked, authorized=True) is revoked
    assert verify_activation(revoked, NEW.period_id, AFTER, ALLOW) is revoked
    assert book(revoked, replace(NEW, period_id="fixture-p3"), AFTER, ALLOW) is None
    for now, period_id in (
        (END - TICK, OLD.terms.period_id),
        (END, NEW.period_id),
        (AFTER, NEW.period_id),
    ):
        result = check(revoked, now, ALLOW, usage=Usage(period_id, now, 0), devices=Devices(1))
        assert result.state is State.REVOKED and result.period is None
        assert not result.access and not result.new_registration
