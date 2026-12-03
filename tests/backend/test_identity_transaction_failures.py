"""Exercise PostgreSQL failure seams in disposable, integer-only tables."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from queue import Queue
from typing import Literal

import psycopg
import pytest
from identity.conftest import ManualUtcClock, WorkerCheckpoint
from identity.conftest import identity_checkpoint as identity_checkpoint
from identity.conftest import identity_clock as identity_clock
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError

from backend.identity_transaction_support import backend_pid, wait_for_blocker

STAGE = text("INSERT INTO gate_item VALUES (10, 10, 1, 10)")
ITEMS = text("SELECT id, payload FROM gate_item ORDER BY id")
INITIAL = [(1, 0)]
STAGED = [(1, 0), (10, 10)]


@pytest.fixture
def fault_database(database: Engine) -> Engine:
    with database.begin() as connection:
        connection.execute(text("CREATE TABLE gate_parent (id integer PRIMARY KEY)"))
        connection.execute(
            text(
                "CREATE TABLE gate_item ("
                "id integer PRIMARY KEY, slot integer NOT NULL UNIQUE, "
                "parent_id integer NOT NULL REFERENCES gate_parent (id), "
                "payload integer NOT NULL)"
            )
        )
        connection.execute(text("INSERT INTO gate_parent VALUES (1), (2)"))
        connection.execute(text("INSERT INTO gate_item VALUES (1, 1, 1, 0)"))
    return database


def items(connection: Connection) -> list[tuple[int, int]]:
    return [(item_id, payload) for item_id, payload in connection.execute(ITEMS)]


class DeadlineReached(Exception):
    """Abort at the fixture's final clock check."""


@pytest.mark.parametrize(
    ("holder_sql", "contender_sql", "returned_id"),
    [
        pytest.param(
            "INSERT INTO gate_item VALUES (2, 3, 1, 0)",
            "INSERT INTO gate_item VALUES (2, 2, 1, 2) RETURNING id",
            2,
            id="primary-key",
        ),
        pytest.param(
            "INSERT INTO gate_item VALUES (3, 2, 1, 0)",
            "INSERT INTO gate_item VALUES (2, 2, 1, 2) RETURNING id",
            2,
            id="unique",
        ),
        pytest.param(
            "SELECT id FROM gate_parent WHERE id = 2 FOR UPDATE",
            "INSERT INTO gate_item VALUES (2, 2, 2, 2) RETURNING id",
            2,
            id="foreign-key",
        ),
        pytest.param(
            "UPDATE gate_item SET payload = 3 WHERE id = 1",
            "UPDATE gate_item SET payload = 2 WHERE id = 1 RETURNING id",
            1,
            id="row",
        ),
    ],
)
def test_deadline_reached_during_late_sql_wait_rolls_back(
    fault_database: Engine,
    identity_clock: ManualUtcClock,
    holder_sql: str,
    contender_sql: str,
    returned_id: int,
) -> None:
    waiting_pids: Queue[int] = Queue(maxsize=1)
    tick = timedelta(microseconds=1)
    deadline = identity_clock() + tick

    def contend() -> None:
        with pytest.raises(DeadlineReached), fault_database.begin() as connection:
            assert identity_clock() < deadline
            connection.execute(STAGE)
            waiting_pids.put_nowait(backend_pid(connection))
            assert connection.execute(text(contender_sql)).scalar_one() == returned_id
            if identity_clock() >= deadline:
                raise DeadlineReached

    with ThreadPoolExecutor(max_workers=1) as workers:
        with fault_database.connect() as observer, fault_database.connect() as holder:
            holding = holder.begin()
            holder.execute(text(holder_sql))
            result = workers.submit(contend)
            wait_for_blocker(
                observer, waiting_pid=waiting_pids.get(timeout=3), blocking_pid=backend_pid(holder)
            )
            assert items(observer) == INITIAL
            assert identity_clock.advance(tick) == deadline
            holding.rollback()
            result.result(timeout=5)
            assert items(observer) == INITIAL


def test_cancel_wait_rolls_back_and_discards_connection(fault_database: Engine) -> None:
    waiting_pids: Queue[int] = Queue(maxsize=1)

    def contend() -> None:
        with fault_database.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(STAGE)
                waiting_pids.put_nowait(backend_pid(connection))
                with pytest.raises(DBAPIError) as failure:
                    connection.execute(text("UPDATE gate_item SET payload = 2 WHERE id = 1"))
                assert isinstance(failure.value.orig, psycopg.errors.QueryCanceled)
                assert failure.value.orig.sqlstate == "57014"
            finally:
                try:
                    transaction.rollback()
                finally:
                    connection.invalidate()
            assert connection.invalidated

    with ThreadPoolExecutor(max_workers=1) as workers:
        with fault_database.connect() as observer, fault_database.connect() as holder:
            holder.execute(text("SELECT id FROM gate_item WHERE id = 1 FOR UPDATE"))
            result = workers.submit(contend)
            waiting_pid = waiting_pids.get(timeout=3)
            wait_for_blocker(observer, waiting_pid=waiting_pid, blocking_pid=backend_pid(holder))
            canceled = observer.execute(
                text("SELECT pg_catalog.pg_cancel_backend(:pid)"), {"pid": waiting_pid}
            ).scalar_one()
            assert canceled is True
            result.result(timeout=5)
            locks_remaining = observer.execute(
                text("SELECT EXISTS (SELECT FROM pg_catalog.pg_locks WHERE pid = :pid)"),
                {"pid": waiting_pid},
            ).scalar_one()
            assert locks_remaining is False
            assert items(observer) == INITIAL
            with fault_database.connect() as replacement:
                assert backend_pid(replacement) != waiting_pid
                assert items(replacement) == INITIAL
                replacement.execute(STAGE)
                replacement.commit()
            assert items(observer) == STAGED


class CommitAcknowledgmentLost(Exception):
    """Simulate an unavailable outcome at the observer-facing seam."""


@pytest.mark.parametrize(
    ("resolution", "visible_outcome", "expected_items"),
    [
        ("cancel-before-commit", "rolled_back", INITIAL),
        ("commit-acknowledged", "committed", STAGED),
        ("server-rollback-ack-lost", "unknown", INITIAL),
        ("server-commit-ack-lost", "unknown", STAGED),
    ],
)
def test_commit_resolution_and_lost_acknowledgment(
    fault_database: Engine,
    identity_checkpoint: WorkerCheckpoint,
    resolution: str,
    visible_outcome: Literal["rolled_back", "committed", "unknown"],
    expected_items: list[tuple[int, int]],
) -> None:
    def write_once() -> Literal["rolled_back", "committed", "unknown"]:
        with fault_database.connect() as connection:
            transaction = connection.begin()
            connection.execute(STAGE)
            identity_checkpoint.pause()
            if resolution == "cancel-before-commit":
                transaction.rollback()
                return "rolled_back"
            try:
                if resolution == "server-rollback-ack-lost":
                    transaction.rollback()
                else:
                    transaction.commit()
                if resolution != "commit-acknowledged":
                    raise CommitAcknowledgmentLost
            except CommitAcknowledgmentLost:
                connection.invalidate()
                assert connection.invalidated
                return "unknown"
            return "committed"

    with ThreadPoolExecutor(max_workers=1) as workers, fault_database.connect() as observer:
        outcome = workers.submit(write_once)
        try:
            identity_checkpoint.wait_until_paused()
            assert not outcome.done()
            assert items(observer) == INITIAL
        finally:
            identity_checkpoint.release()
        assert outcome.result(timeout=5) == visible_outcome
        assert items(observer) == expected_items
