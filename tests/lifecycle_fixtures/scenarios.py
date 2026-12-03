"""Standalone assertions on the in-memory lifecycle model."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from .model import (
    FRESHNESS,
    FUTURE_SKEW,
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
    record_usage,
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


@pytest.mark.parametrize(
    ("age", "freshness"),
    [
        (FRESHNESS - TICK, Freshness.FRESH),
        (FRESHNESS, Freshness.STALE),
        (FRESHNESS + TICK, Freshness.STALE),
    ],
)
def test_verified_exhaustion_survives_outage_and_replay(
    age: timedelta, freshness: Freshness
) -> None:
    verified = Usage(OLD.terms.period_id, START, OLD.terms.limit)
    original = Grant(OLD)
    grant = record_usage(original, START, verified)
    assert not original.usage_history and grant.usage_history == (verified,)

    now = START + age
    missing = check(grant, now, ALLOW, devices=Devices(1))
    assert missing.state is State.EXHAUSTED and missing.period is OLD
    assert missing.freshness is Freshness.UNKNOWN and missing.remaining is None
    assert not missing.access and not missing.new_registration

    assert record_usage(grant, now, verified) is grant
    replay = check(grant, now, ALLOW, usage=verified, devices=Devices(1))
    assert replay.state is State.EXHAUSTED and replay.period is OLD
    assert replay.freshness is freshness and replay.remaining == 0
    assert not replay.access and not replay.new_registration


RECORDED = START + BEFORE
EXHAUSTED = Usage(OLD.terms.period_id, RECORDED, OLD.terms.limit)
OBSERVATION_CHECK = RECORDED + timedelta(minutes=1)


@pytest.mark.parametrize(
    "observation",
    [
        pytest.param(
            replace(EXHAUSTED, observed_at=RECORDED - FRESHNESS, used=0), id="stale-lower"
        ),
        pytest.param(replace(EXHAUSTED, observed_at=RECORDED - TICK, used=0), id="earlier-lower"),
        pytest.param(
            replace(EXHAUSTED, observed_at=RECORDED - TICK, used=OLD.terms.limit + 1),
            id="earlier-higher",
        ),
        pytest.param(replace(EXHAUSTED, observed_at=RECORDED + TICK, used=0), id="later-lower"),
        pytest.param(replace(EXHAUSTED, used=0), id="same-time-lower"),
        pytest.param(replace(EXHAUSTED, used=OLD.terms.limit + 1), id="same-time-higher"),
        pytest.param(replace(EXHAUSTED, period_id="foreign-period", used=0), id="wrong-period"),
        pytest.param(replace(EXHAUSTED, used=MAX_BYTES + 1), id="invalid-bytes"),
        pytest.param(
            replace(EXHAUSTED, observed_at=OBSERVATION_CHECK + FUTURE_SKEW + TICK), id="future-skew"
        ),
    ],
)
def test_unusable_observation_cannot_overwrite_verified_exhaustion(observation: Usage) -> None:
    grant = record_usage(Grant(OLD), RECORDED, EXHAUSTED)
    assert record_usage(grant, OBSERVATION_CHECK, observation) is grant
    assert grant.usage_history == (EXHAUSTED,)
    result = check(grant, OBSERVATION_CHECK, ALLOW, usage=observation, devices=Devices(1))
    assert result.state is State.EXHAUSTED and result.period is OLD
    assert result.freshness is Freshness.UNKNOWN and result.remaining is None
    assert not result.access and not result.new_registration


def test_missing_and_conflicting_evidence_fail_closed_until_fresh_verified_usage() -> None:
    verified = Usage(OLD.terms.period_id, RECORDED, 1)
    grant = record_usage(Grant(OLD), RECORDED, verified)
    earlier = replace(verified, observed_at=RECORDED - TICK, used=OLD.terms.limit)
    conflict = replace(verified, used=OLD.terms.limit)
    for observation in (None, earlier, conflict):
        result = check(grant, OBSERVATION_CHECK, ALLOW, usage=observation, devices=Devices(1))
        assert result.state is State.ACTIVE
        assert result.freshness is Freshness.UNKNOWN and result.remaining is None
        assert not result.access and not result.new_registration
    assert record_usage(grant, OBSERVATION_CHECK, earlier) is grant
    assert record_usage(grant, OBSERVATION_CHECK, conflict) is grant

    now = RECORDED + FRESHNESS
    stale = check(grant, now, ALLOW, usage=verified, devices=Devices(1))
    assert stale.freshness is Freshness.STALE and stale.remaining == OLD.terms.limit - 1
    assert not stale.access and not stale.new_registration

    fresh = Usage(OLD.terms.period_id, now, 2)
    recovered = record_usage(grant, now, fresh)
    assert grant.usage_history == (verified,) and recovered.usage_history == (fresh,)
    result = check(recovered, now, ALLOW, usage=fresh, devices=Devices(1))
    assert result.state is State.ACTIVE and result.freshness is Freshness.FRESH
    assert result.remaining == OLD.terms.limit - 2 and result.access and result.new_registration


@pytest.mark.parametrize("activated_at", [END, AFTER], ids=["at-cutover", "late-activation"])
def test_successor_usage_is_independent_of_retained_predecessor(activated_at: datetime) -> None:
    before_end = END - TICK
    exhausted = Usage(OLD.terms.period_id, before_end, OLD.terms.limit)
    grant = record_usage(booked(), before_end, exhausted)
    early_new = Usage(NEW.period_id, before_end, 0)
    old_at_end = Usage(OLD.terms.period_id, END, OLD.terms.limit + 1)
    for premature_observation in (early_new, old_at_end):
        assert record_usage(grant, before_end, premature_observation) is grant
        prior = check(grant, before_end, ALLOW, usage=premature_observation, devices=Devices(1))
        assert prior.state is State.EXHAUSTED and prior.period is OLD
        assert prior.freshness is Freshness.UNKNOWN and prior.remaining is None
        assert not prior.access and not prior.new_registration

    if activated_at > END:
        pending = check(grant, END, ALLOW, usage=exhausted, devices=Devices(1))
        assert pending.state is State.PENDING and pending.period is None
        assert not pending.access and not pending.new_registration
        assert record_usage(grant, END, Usage(NEW.period_id, END, 0)) is grant

    successor = verify_activation(grant, NEW.period_id, activated_at, ALLOW)
    premature = Usage(NEW.period_id, activated_at - TICK, 0)
    for observation in (None, exhausted, old_at_end, premature):
        result = check(successor, activated_at, ALLOW, usage=observation, devices=Devices(1))
        assert result.state is State.ACTIVE and result.period == Period(NEW, activated_at)
        assert result.freshness is Freshness.UNKNOWN and result.remaining is None
        assert not result.access and not result.new_registration
        if observation is not None:
            assert record_usage(successor, activated_at, observation) is successor

    baseline = Usage(NEW.period_id, activated_at, 0)
    successor = record_usage(successor, activated_at, baseline)
    assert successor.usage_history == (exhausted, baseline)
    result = check(successor, activated_at, ALLOW, usage=baseline, devices=Devices(1))
    assert result.state is State.ACTIVE and result.freshness is Freshness.FRESH
    assert result.remaining == NEW.limit and result.access and result.new_registration

    later = activated_at + TICK
    new_exhausted = Usage(NEW.period_id, later, NEW.limit)
    successor = record_usage(successor, later, new_exhausted)
    assert successor.usage_history == (exhausted, new_exhausted)
    result = check(successor, later, ALLOW, devices=Devices(1))
    assert result.state is State.EXHAUSTED and result.period == Period(NEW, activated_at)
    assert not result.access and not result.new_registration


def test_hold_release_expiry_and_revocation_preserve_usage_history() -> None:
    grant = record_usage(Grant(OLD), RECORDED, EXHAUSTED)
    held = hold(grant, authorized=True)
    suspended = check(held, END - TICK, ALLOW, devices=Devices(1))
    assert suspended.state is State.SUSPENDED and suspended.underlying is State.EXHAUSTED
    assert not suspended.access and not suspended.new_registration
    released = release(held, authorized=True)
    assert released.usage_history == (EXHAUSTED,)
    assert check(released, END - TICK, ALLOW).state is State.EXHAUSTED
    expired = check(released, END, ALLOW, devices=Devices(1))
    assert expired.state is State.EXPIRED and expired.period is None
    assert not expired.access and not expired.new_registration

    revoked = revoke(held, authorized=True)
    later = RECORDED + TICK
    observation = Usage(OLD.terms.period_id, later, OLD.terms.limit + 1)
    assert record_usage(revoked, later, observation) is revoked
    assert revoked.usage_history == (EXHAUSTED,)
    result = check(revoked, later, ALLOW, usage=observation, devices=Devices(1))
    assert result.state is State.REVOKED and result.period is None
    assert not result.access and not result.new_registration
