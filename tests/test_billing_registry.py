"""PAY-T5/T6 use synthetic currency metadata and observations without networking."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import cast

import pytest
from parallel_api.billing.registry import (
    BillingError,
    Capability,
    Channel,
    Currency,
    ErrorCode,
    EventKind,
    PaymentRegistry,
    ProviderSpec,
    ProviderState,
    Route,
    RoutingPolicy,
    StoredOrderRoute,
    SyntheticEvent,
)
from parallel_api.billing.synthetic import InMemoryPaymentAdapter

WEB = Route(Channel.WEB, Currency("TST", 2))
TELEGRAM = Route(Channel.TELEGRAM, Currency("SIM", 0))
ROUTES = frozenset({WEB, TELEGRAM})
CAPABILITIES = frozenset({Capability.RECONCILIATION, Capability.FULL_REFUND})


def test_concurrent_duplicate_registration_cannot_replace_original_adapter() -> None:
    registry = PaymentRegistry()
    spec = ProviderSpec("dummy", ROUTES, CAPABILITIES)
    order = StoredOrderRoute("dummy", "fixture-order")
    ready = Barrier(2, timeout=5)

    def register(event_id: str) -> str | None:
        event = SyntheticEvent(order, event_id, EventKind.CONFIRMED)
        ready.wait()
        try:
            registry.register(spec, InMemoryPaymentAdapter({order: (event,)}))
        except BillingError as failure:
            assert failure.code is ErrorCode.DUPLICATE_PROVIDER
            return None
        return event_id

    with ThreadPoolExecutor(max_workers=2) as pool:
        registered = list(pool.map(register, ["fixture-a", "fixture-b"]))

    (winner,) = [event_id for event_id in registered if event_id is not None]
    (event,) = registry.reconcile(order)
    assert event.event_id == winner


def test_unknown_provider_fails_on_selection_configuration_and_historical_route() -> None:
    registry = PaymentRegistry()
    for operation in (
        lambda: registry.select_for_new("absent", WEB),
        lambda: registry.configure("absent", RoutingPolicy()),
        lambda: registry.historical("absent"),
        lambda: registry.reconcile(StoredOrderRoute("absent", "fixture-order")),
    ):
        with pytest.raises(BillingError) as failure:
            operation()
        assert failure.value.code is ErrorCode.UNKNOWN_PROVIDER


def test_new_choices_are_disabled_by_default_and_ordered_deterministically() -> None:
    registry = PaymentRegistry()
    for provider_id in ["dummy-c", "dummy-b", "dummy-a", "dummy-disabled"]:
        registry.register(ProviderSpec(provider_id, ROUTES), InMemoryPaymentAdapter({}))

    assert registry.eligible(WEB) == ()
    assert registry.historical("dummy-a").policy.state is ProviderState.DISABLED
    for provider_id, order in [("dummy-c", 1), ("dummy-b", 0), ("dummy-a", 0)]:
        registry.configure(provider_id, RoutingPolicy(ProviderState.ENABLED, ROUTES, order))

    options = registry.eligible(WEB)
    assert [view.spec.provider_id for view in options] == ["dummy-a", "dummy-b", "dummy-c"]
    assert registry.select_for_new("dummy-b", WEB) == options[1]
    with pytest.raises(BillingError) as failure:
        registry.select_for_new("dummy-disabled", WEB)
    assert failure.value.code is ErrorCode.PROVIDER_UNAVAILABLE


def test_route_requires_matching_channel_currency_and_exponent() -> None:
    registry = PaymentRegistry()
    registry.register(ProviderSpec("dummy", ROUTES), InMemoryPaymentAdapter({}))
    registry.configure("dummy", RoutingPolicy(ProviderState.ENABLED, frozenset({WEB})))
    assert registry.eligible(WEB)
    for ineligible in (
        TELEGRAM,
        Route(Channel.WEB, TELEGRAM.currency),
        Route(Channel.TELEGRAM, WEB.currency),
        Route(Channel.WEB, Currency("TST", 0)),
    ):
        assert registry.eligible(ineligible) == ()
        with pytest.raises(BillingError) as failure:
            registry.select_for_new("dummy", ineligible)
        assert failure.value.code is ErrorCode.ROUTE_INELIGIBLE


@pytest.mark.parametrize(
    "invalid",
    [
        RoutingPolicy(ProviderState.ENABLED),
        RoutingPolicy(display_order=-1),
        RoutingPolicy(ProviderState.ENABLED, frozenset({Route(Channel.WEB, TELEGRAM.currency)})),
    ],
)
def test_invalid_policy_does_not_change_previous_routing(invalid: RoutingPolicy) -> None:
    registry = PaymentRegistry()
    registry.register(ProviderSpec("dummy", ROUTES), InMemoryPaymentAdapter({}))
    current = RoutingPolicy(ProviderState.ENABLED, frozenset({WEB}))
    registry.configure("dummy", current)

    with pytest.raises(BillingError) as failure:
        registry.configure("dummy", invalid)
    assert failure.value.code is ErrorCode.INVALID_POLICY
    assert registry.select_for_new("dummy", WEB).policy == current


def test_drain_disable_and_reenable_preserve_historical_route_and_capabilities() -> None:
    class SecondFakeAdapter:
        def read_events(self, order: StoredOrderRoute, /) -> tuple[SyntheticEvent, ...]:
            assert order.provider_id == "dummy-next"
            return (SyntheticEvent(order, "other-fixture", EventKind.CONFIRMED),)

    registry = PaymentRegistry()
    order = StoredOrderRoute("dummy-first", "fixture-order")
    pending_observation = SyntheticEvent(order, "fixture-2", EventKind.REFUNDED)
    earlier_observation = SyntheticEvent(order, "fixture-1", EventKind.CONFIRMED)
    # Observations retain their received order and duplicates. They have no side effects.
    events = (pending_observation, earlier_observation, earlier_observation)
    registry.register(
        ProviderSpec(order.provider_id, ROUTES, CAPABILITIES),
        InMemoryPaymentAdapter({order: events}),
    )
    registry.register(ProviderSpec("dummy-next", ROUTES, CAPABILITIES), SecondFakeAdapter())
    registry.configure(order.provider_id, RoutingPolicy(ProviderState.ENABLED, ROUTES))
    registry.configure("dummy-next", RoutingPolicy(ProviderState.ENABLED, ROUTES))
    originally_offered = registry.select_for_new(order.provider_id, WEB)
    second_order = StoredOrderRoute("dummy-next", order.provider_order_ref)
    assert registry.reconcile(second_order) == (
        SyntheticEvent(second_order, "other-fixture", EventKind.CONFIRMED),
    )

    for state in (ProviderState.DRAINING, ProviderState.DISABLED):
        registry.configure(order.provider_id, RoutingPolicy(state))
        assert [view.spec.provider_id for view in registry.eligible(WEB)] == ["dummy-next"]
        with pytest.raises(BillingError) as failure:
            registry.select_for_new(originally_offered.spec.provider_id, WEB)
        assert failure.value.code is ErrorCode.PROVIDER_UNAVAILABLE
        historical = registry.historical(order.provider_id)
        assert historical.policy.state is state
        assert historical.spec.capabilities == CAPABILITIES
        assert registry.reconcile(order) == events

    registry.configure(
        order.provider_id, RoutingPolicy(ProviderState.ENABLED, frozenset({TELEGRAM}))
    )
    assert registry.select_for_new(order.provider_id, TELEGRAM).spec == originally_offered.spec
    assert [view.spec.provider_id for view in registry.eligible(WEB)] == ["dummy-next"]


def test_historical_routing_requires_the_requested_capability() -> None:
    registry = PaymentRegistry()
    order = StoredOrderRoute("dummy", "fixture-order")
    registry.register(
        ProviderSpec(order.provider_id, ROUTES, frozenset({Capability.REVERSAL_EVENTS})),
        InMemoryPaymentAdapter({order: (SyntheticEvent(order, "fixture", EventKind.REVERSED),)}),
    )
    with pytest.raises(BillingError) as failure:
        registry.reconcile(order)
    assert failure.value.code is ErrorCode.CAPABILITY_UNAVAILABLE


def test_adapter_failure_has_no_raw_details_logs_or_chained_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    marker = "synthetic-sensitive-diagnostic"

    class UnavailableFake:
        def read_events(self, order: StoredOrderRoute, /) -> tuple[SyntheticEvent, ...]:
            raise TimeoutError(marker)

    registry = PaymentRegistry()
    order = StoredOrderRoute("dummy", marker)
    registry.register(ProviderSpec(order.provider_id, ROUTES, CAPABILITIES), UnavailableFake())

    with pytest.raises(BillingError) as failure:
        registry.reconcile(order)
    assert failure.value.code is ErrorCode.ADAPTER_UNAVAILABLE
    assert str(failure.value) == "adapter_unavailable"
    assert failure.value.__context__ is None
    assert failure.value.__cause__ is None
    event = SyntheticEvent(order, marker, EventKind.CONFIRMED)
    assert marker not in repr(event)
    assert not caplog.records


@pytest.mark.parametrize(
    "response",
    [
        (),
        [],
        ("synthetic-raw-payload",),
        (
            SyntheticEvent(
                StoredOrderRoute("dummy-other", "fixture-ref"), "fixture", EventKind.CONFIRMED
            ),
        ),
        (
            SyntheticEvent(
                StoredOrderRoute("dummy", "different-ref"), "fixture", EventKind.CONFIRMED
            ),
        ),
    ],
    ids=["no-observations", "not-tuple", "wrong-type", "wrong-provider", "wrong-ref"],
)
def test_reconciliation_rejects_invalid_or_misrouted_results(response: object) -> None:
    class MisbehavingFake:
        def read_events(self, order: StoredOrderRoute, /) -> tuple[SyntheticEvent, ...]:
            return cast(tuple[SyntheticEvent, ...], response)

    registry = PaymentRegistry()
    order = StoredOrderRoute("dummy", "fixture-ref")
    registry.register(ProviderSpec(order.provider_id, ROUTES, CAPABILITIES), MisbehavingFake())
    if isinstance(response, tuple) and not response:
        assert registry.reconcile(order) == ()
    else:
        with pytest.raises(BillingError) as failure:
            registry.reconcile(order)
        assert failure.value.code is ErrorCode.INVALID_ADAPTER_RESPONSE


@pytest.mark.parametrize(("code", "exponent"), [("tst", 2), ("TST", -1), ("TST", True)])
def test_currency_metadata_validation(code: str, exponent: int) -> None:
    with pytest.raises(ValueError):
        Currency(code, exponent)
