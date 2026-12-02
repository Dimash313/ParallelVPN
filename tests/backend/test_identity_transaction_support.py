"""Exercise identity fixture scheduling with an advisory lock and no schema changes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from queue import Queue
from typing import Literal

import pytest
from identity.conftest import ManualUtcClock
from identity.conftest import identity_clock as identity_clock
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.identity_transaction_support import backend_pid, wait_for_blocker

LOCK = text("SELECT pg_catalog.pg_advisory_xact_lock(204, 1)")


@pytest.mark.parametrize("resolution", ["commit", "rollback"])
def test_clock_advance_during_observed_database_wait(
    database: Engine, identity_clock: ManualUtcClock, resolution: Literal["commit", "rollback"]
) -> None:
    waiting_pids: Queue[int] = Queue(maxsize=1)

    def observe_time_around_lock() -> tuple[datetime, datetime]:
        with database.begin() as waiting:
            before = identity_clock()
            waiting_pids.put_nowait(backend_pid(waiting))
            waiting.execute(LOCK)
            return before, identity_clock()

    started_at = identity_clock()
    tick = timedelta(microseconds=1)
    with ThreadPoolExecutor(max_workers=1) as workers:
        with database.connect() as holder, database.connect() as observer:
            transaction = holder.begin()
            holder_pid = backend_pid(holder)
            holder.execute(LOCK)
            observation = workers.submit(observe_time_around_lock)
            # Closing the holder also releases its lock if the observation or assertion fails.
            wait_for_blocker(
                observer, waiting_pid=waiting_pids.get(timeout=3), blocking_pid=holder_pid
            )
            assert not observation.done()
            identity_clock.advance(tick)
            if resolution == "commit":
                transaction.commit()
            else:
                transaction.rollback()
        assert observation.result(timeout=5) == (started_at, started_at + tick)


def test_unrelated_transactions_do_not_report_a_wait(database: Engine) -> None:
    with database.connect() as first, database.connect() as second, database.connect() as observer:
        with pytest.raises(TimeoutError, match="expected transaction blocker"):
            wait_for_blocker(
                observer,
                waiting_pid=backend_pid(first),
                blocking_pid=backend_pid(second),
                timeout=0,
            )
