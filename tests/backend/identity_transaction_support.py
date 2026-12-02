"""Observe database contention in future identity tests using the disposable engine."""

from time import monotonic, sleep

from sqlalchemy import text
from sqlalchemy.engine import Connection


def backend_pid(connection: Connection) -> int:
    pid = connection.execute(text("SELECT pg_catalog.pg_backend_pid()")).scalar_one()
    assert isinstance(pid, int)
    return pid


def wait_for_blocker(
    observer: Connection, *, waiting_pid: int, blocking_pid: int, timeout: float = 3
) -> None:
    """Wait for PostgreSQL to report the specified blocker from a third connection."""
    if waiting_pid == blocking_pid or backend_pid(observer) in (waiting_pid, blocking_pid):
        raise ValueError("Use separate waiting, blocking and observing PostgreSQL connections")

    check = text("SELECT :blocking_pid = ANY(pg_catalog.pg_blocking_pids(:waiting_pid))")
    params = {"blocking_pid": blocking_pid, "waiting_pid": waiting_pid}
    end = monotonic() + timeout
    while True:
        if observer.execute(check, params).scalar_one() is True:
            return
        remaining = end - monotonic()
        if remaining <= 0:
            raise TimeoutError("PostgreSQL did not report the expected transaction blocker")
        # Pace observation queries. Ordering comes from PostgreSQL, not this delay.
        sleep(min(remaining, 0.01))
