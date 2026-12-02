"""Verify the fixture choreography without an application or data store."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from identity.conftest import ManualUtcClock, WorkerCheckpoint


def test_worker_observes_controlled_time_on_either_side_of_pause(
    identity_clock: ManualUtcClock, identity_checkpoint: WorkerCheckpoint
) -> None:
    def observe_time() -> tuple[datetime, datetime]:
        before = identity_clock()
        identity_checkpoint.pause()
        return before, identity_clock()

    start = identity_clock()
    tick = timedelta(microseconds=1)
    with ThreadPoolExecutor(max_workers=1) as executor:
        observation = executor.submit(observe_time)
        try:
            identity_checkpoint.wait_until_paused()
            assert not observation.done()
            identity_clock.advance(tick)
        finally:
            identity_checkpoint.release()
        assert observation.result(timeout=5) == (start, start + tick)
