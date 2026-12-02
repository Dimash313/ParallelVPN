"""Exercise generic invariants in a disposable database, using synthetic records only."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from queue import Queue
from typing import Literal

import pytest
from backend.conftest import database as database
from backend.conftest import postgres_socket as postgres_socket
from backend.identity_transaction_support import backend_pid, wait_for_blocker
from identity.conftest import ManualUtcClock
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

INSERT_RESERVATION = text("""
    INSERT INTO fixture_reservation (slot, claimant) VALUES (:slot, :claimant)
    ON CONFLICT (slot) DO NOTHING RETURNING claimant
""")
INSERT_RECEIPT = text("""
    INSERT INTO fixture_receipt (request_key, fingerprint) VALUES (:key, :fingerprint)
    ON CONFLICT (request_key) DO NOTHING RETURNING fingerprint
""")
RESERVATIONS = text("SELECT slot, claimant, state FROM fixture_reservation ORDER BY slot")
RECEIPTS = text("SELECT request_key, fingerprint FROM fixture_receipt ORDER BY request_key")
RESERVATION = {"slot": "slot-a", "claimant": "claim-a"}
RECEIPT = {"key": "request-a", "fingerprint": "fixture-fingerprint-a"}
LOCK = text("SELECT pg_catalog.pg_advisory_xact_lock(:lock_class, :lock_key)")
TRY_LOCK = text("SELECT pg_catalog.pg_try_advisory_xact_lock(:lock_class, :lock_key)")
LOCK_KEYS = ((204, 1), (205, 1), (205, 2), (206, 1), (207, 1))
TICK = timedelta(microseconds=1)


@pytest.fixture
def fixture_database(database: Engine) -> Engine:
    with database.begin() as connection:
        connection.execute(
            text("""
            CREATE TABLE fixture_reservation (
                slot text PRIMARY KEY,
                claimant text NOT NULL,
                state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'confirmed'))
            )
        """)
        )
        connection.execute(
            text("""
            CREATE TABLE fixture_receipt (
                request_key text PRIMARY KEY,
                fingerprint text NOT NULL
            )
        """)
        )
    return database


@pytest.mark.parametrize("staged_reservation", [False, True], ids=["one-write", "two-writes"])
def test_rollback_preserves_only_previously_committed_records(
    fixture_database: Engine, staged_reservation: bool
) -> None:
    with fixture_database.begin() as setup:
        setup.execute(INSERT_RESERVATION, {"slot": "slot-before", "claimant": "claim-before"})

    with fixture_database.connect() as observer:
        with (
            pytest.raises(RuntimeError, match="injected rollback"),
            fixture_database.begin() as writer,
        ):
            assert writer.execute(INSERT_RECEIPT, RECEIPT).scalar_one() == RECEIPT["fingerprint"]
            if staged_reservation:
                assert (
                    writer.execute(INSERT_RESERVATION, RESERVATION).scalar_one()
                    == RESERVATION["claimant"]
                )
            assert observer.execute(RECEIPTS).all() == []
            assert observer.execute(RESERVATIONS).all() == [
                ("slot-before", "claim-before", "pending")
            ]
            raise RuntimeError("injected rollback")

        assert observer.execute(RECEIPTS).all() == []
        assert observer.execute(RESERVATIONS).all() == [("slot-before", "claim-before", "pending")]
        with fixture_database.begin() as retry:
            assert retry.execute(INSERT_RECEIPT, RECEIPT).scalar_one() == RECEIPT["fingerprint"]
            assert (
                retry.execute(INSERT_RESERVATION, RESERVATION).scalar_one()
                == RESERVATION["claimant"]
            )

        assert observer.execute(RECEIPTS).all() == [(RECEIPT["key"], RECEIPT["fingerprint"])]
        assert observer.execute(RESERVATIONS).all() == [
            ("slot-a", "claim-a", "pending"),
            ("slot-before", "claim-before", "pending"),
        ]


@pytest.mark.parametrize("first_commits", [True, False], ids=["commit", "rollback"])
def test_contended_reservation_has_one_committed_claim(
    fixture_database: Engine, first_commits: bool
) -> None:
    waiting_pids: Queue[int] = Queue(maxsize=1)

    def compete() -> str | None:
        with fixture_database.begin() as contender:
            waiting_pids.put_nowait(backend_pid(contender))
            result = contender.execute(
                INSERT_RESERVATION, {"slot": "slot-a", "claimant": "claim-b"}
            ).scalar_one_or_none()
            assert result is None or isinstance(result, str)
            return result

    with ThreadPoolExecutor(max_workers=1) as workers:
        with fixture_database.connect() as first, fixture_database.connect() as observer:
            transaction = first.begin()
            assert first.execute(INSERT_RESERVATION, RESERVATION).scalar_one() == "claim-a"
            second = workers.submit(compete)
            wait_for_blocker(
                observer, waiting_pid=waiting_pids.get(timeout=3), blocking_pid=backend_pid(first)
            )
            assert observer.execute(RESERVATIONS).all() == []
            if first_commits:
                transaction.commit()
            else:
                transaction.rollback()
        assert second.result(timeout=5) == (None if first_commits else "claim-b")

    with fixture_database.connect() as observer:
        winner = "claim-a" if first_commits else "claim-b"
        assert observer.execute(RESERVATIONS).all() == [("slot-a", winner, "pending")]


def _lock_params(key: tuple[int, int]) -> dict[str, int]:
    lock_class, lock_key = key
    return {"lock_class": lock_class, "lock_key": lock_key}


@pytest.mark.parametrize(
    "ticks", [1, 2, 3], ids=["before-deadline", "at-deadline", "after-deadline"]
)
def test_stable_lock_order_and_clock_after_wait(fixture_database: Engine, ticks: int) -> None:
    clock = ManualUtcClock()
    start = clock()
    deadline = start + 2 * TICK
    waiting_pids: Queue[int] = Queue(maxsize=1)

    def take_locks() -> tuple[list[tuple[int, int]], datetime, datetime]:
        requested_keys = reversed(LOCK_KEYS)
        acquired = []
        with fixture_database.begin() as waiter:
            before = clock()
            waiting_pids.put_nowait(backend_pid(waiter))
            for key in sorted(requested_keys):
                waiter.execute(LOCK, _lock_params(key))
                acquired.append(key)
            after = clock()
            if after < deadline:
                assert (
                    waiter.execute(INSERT_RECEIPT, RECEIPT).scalar_one() == RECEIPT["fingerprint"]
                )
        return acquired, before, after

    with ThreadPoolExecutor(max_workers=1) as workers:
        with fixture_database.begin() as holder:
            holder.execute(LOCK, _lock_params(LOCK_KEYS[0]))
            observation = workers.submit(take_locks)
            with fixture_database.begin() as observer:
                wait_for_blocker(
                    observer,
                    waiting_pid=waiting_pids.get(timeout=3),
                    blocking_pid=backend_pid(holder),
                )
                # A waiter that took a later lock first would make at least one probe fail.
                for later_key in LOCK_KEYS[1:]:
                    assert observer.execute(TRY_LOCK, _lock_params(later_key)).scalar_one() is True
                clock.advance(ticks * TICK)
        assert observation.result(timeout=5) == (list(LOCK_KEYS), start, start + ticks * TICK)

    expected = [(RECEIPT["key"], RECEIPT["fingerprint"])] if ticks == 1 else []
    with fixture_database.connect() as observer:
        assert observer.execute(RECEIPTS).all() == expected


def _replay_receipt(connection: Connection, fingerprint: str) -> Literal["replayed", "conflict"]:
    assert (
        connection.execute(
            INSERT_RECEIPT, {"key": RECEIPT["key"], "fingerprint": fingerprint}
        ).scalar_one_or_none()
        is None
    )
    stored = connection.execute(
        text("SELECT fingerprint FROM fixture_receipt WHERE request_key = :key"),
        {"key": RECEIPT["key"]},
    ).scalar_one()
    return "replayed" if fingerprint == stored else "conflict"


@pytest.mark.parametrize(
    ("fingerprint", "expected"),
    [("fixture-fingerprint-a", "replayed"), ("fixture-fingerprint-b", "conflict")],
    ids=["exact", "changed"],
)
def test_replay_preserves_original_records(
    fixture_database: Engine, fingerprint: str, expected: str
) -> None:
    with fixture_database.begin() as original:
        original.execute(INSERT_RECEIPT, RECEIPT)
        original.execute(INSERT_RESERVATION, RESERVATION)
    with fixture_database.begin() as retry:
        assert _replay_receipt(retry, fingerprint) == expected
    with fixture_database.connect() as observer:
        assert observer.execute(RECEIPTS).all() == [(RECEIPT["key"], RECEIPT["fingerprint"])]
        assert observer.execute(RESERVATIONS).all() == [("slot-a", "claim-a", "pending")]


def test_ambiguous_observation_keeps_reservation_pending(fixture_database: Engine) -> None:
    confirm = text("""
        UPDATE fixture_reservation SET state = 'confirmed'
        WHERE slot = :slot AND state = 'pending' AND :definitive
        RETURNING state
    """)
    with fixture_database.begin() as admit:
        admit.execute(INSERT_RECEIPT, RECEIPT)
        admit.execute(INSERT_RESERVATION, RESERVATION)
    with fixture_database.begin() as ambiguous:
        assert (
            ambiguous.execute(confirm, {"slot": "slot-a", "definitive": False}).scalar_one_or_none()
            is None
        )
    with fixture_database.begin() as retry:
        assert _replay_receipt(retry, RECEIPT["fingerprint"]) == "replayed"
        assert (
            retry.execute(
                INSERT_RESERVATION, {"slot": "slot-a", "claimant": "claim-b"}
            ).scalar_one_or_none()
            is None
        )
        assert retry.execute(RESERVATIONS).all() == [("slot-a", "claim-a", "pending")]
    with fixture_database.begin() as observation:
        assert (
            observation.execute(confirm, {"slot": "slot-a", "definitive": True}).scalar_one()
            == "confirmed"
        )
    with fixture_database.connect() as observer:
        assert observer.execute(RESERVATIONS).all() == [("slot-a", "claim-a", "confirmed")]
        assert observer.execute(RECEIPTS).all() == [(RECEIPT["key"], RECEIPT["fingerprint"])]
