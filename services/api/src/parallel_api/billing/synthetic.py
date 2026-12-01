"""Offline fake adapter backed only by in-memory fixtures."""

from collections.abc import Mapping

from parallel_api.billing.registry import StoredOrderRoute, SyntheticEvent


class InMemoryPaymentAdapter:
    def __init__(self, fixtures: Mapping[StoredOrderRoute, tuple[SyntheticEvent, ...]]) -> None:
        self._fixtures = dict(fixtures)

    def read_events(self, order: StoredOrderRoute, /) -> tuple[SyntheticEvent, ...]:
        return self._fixtures.get(order, ())
