"""Deterministic time and worker coordination for synthetic tests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from threading import Event, Lock

import pytest


class ManualUtcClock:
    def __init__(self) -> None:
        self._now = datetime(2030, 1, 1, tzinfo=UTC)
        self._lock = Lock()

    def __call__(self) -> datetime:
        with self._lock:
            return self._now

    def advance(self, delta: timedelta) -> datetime:
        if delta < timedelta(0):
            raise ValueError("The synthetic UTC clock can only advance")
        with self._lock:
            self._now += delta
            return self._now


class WorkerCheckpoint:
    """A bounded single-use pause at a caller-selected test hook."""

    def __init__(self) -> None:
        self._arrived = Event()
        self._released = Event()

    def pause(self) -> None:
        self._arrived.set()
        if not self._released.wait(timeout=5):
            raise TimeoutError("The test did not release the worker checkpoint")

    def wait_until_paused(self) -> None:
        if not self._arrived.wait(timeout=5):
            raise TimeoutError("The worker did not reach the test checkpoint")

    def release(self) -> None:
        self._released.set()


@pytest.fixture
def identity_clock() -> ManualUtcClock:
    return ManualUtcClock()


@pytest.fixture
def identity_checkpoint() -> Iterator[WorkerCheckpoint]:
    checkpoint = WorkerCheckpoint()
    try:
        yield checkpoint
    finally:
        checkpoint.release()
