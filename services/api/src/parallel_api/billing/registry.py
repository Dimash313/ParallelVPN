"""Provider metadata, new-order eligibility and synthetic historical routing."""

import re
from dataclasses import dataclass, field, replace
from enum import StrEnum
from threading import Lock
from typing import Protocol


class Channel(StrEnum):
    TELEGRAM = "telegram"
    WEB = "web"


class ProviderState(StrEnum):
    ENABLED = "enabled"
    DRAINING = "draining"
    DISABLED = "disabled"


class Capability(StrEnum):
    RECONCILIATION = "reconciliation"
    FULL_REFUND = "full_refund"
    PARTIAL_REFUND = "partial_refund"
    REVERSAL_EVENTS = "reversal_events"


class ErrorCode(StrEnum):
    DUPLICATE_PROVIDER = "duplicate_provider"
    UNKNOWN_PROVIDER = "unknown_provider"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    ROUTE_INELIGIBLE = "route_ineligible"
    INVALID_POLICY = "invalid_policy"
    CAPABILITY_UNAVAILABLE = "capability_unavailable"
    ADAPTER_UNAVAILABLE = "adapter_unavailable"
    INVALID_ADAPTER_RESPONSE = "invalid_adapter_response"


class BillingError(Exception):
    """A fixed code suitable for diagnostics without request or provider details."""

    def __init__(self, code: ErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class Currency:
    code: str
    minor_unit_exponent: int

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Z]{3}", self.code):
            raise ValueError("Invalid currency code")
        if type(self.minor_unit_exponent) is not int or self.minor_unit_exponent < 0:
            raise ValueError("Invalid minor-unit exponent")


@dataclass(frozen=True, slots=True)
class Route:
    channel: Channel
    currency: Currency


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """Identity and capabilities fixed by the integrated adapter registration."""

    provider_id: str
    supported_routes: frozenset[Route]
    capabilities: frozenset[Capability] = frozenset()

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", self.provider_id):
            raise ValueError("Invalid provider ID")


@dataclass(frozen=True, slots=True)
class RoutingPolicy:
    """Non-secret routing settings. Channel and currency restrictions are paired."""

    state: ProviderState = ProviderState.DISABLED
    allowed_routes: frozenset[Route] = frozenset()
    display_order: int = 0


@dataclass(frozen=True, slots=True)
class ProviderView:
    spec: ProviderSpec
    policy: RoutingPolicy


@dataclass(frozen=True, slots=True)
class StoredOrderRoute:
    """Provider identity and reference taken from a trusted historical record."""

    provider_id: str
    provider_order_ref: str = field(repr=False)


class EventKind(StrEnum):
    CONFIRMED = "confirmed"
    REFUNDED = "refunded"
    REVERSED = "reversed"


@dataclass(frozen=True, slots=True)
class SyntheticEvent:
    """Fixture observation with no authentication or financial effect."""

    source: StoredOrderRoute
    event_id: str = field(repr=False)
    kind: EventKind


class PaymentAdapter(Protocol):
    """Read-only portion of the proposed adapter boundary exercised with fixtures."""

    def read_events(self, order: StoredOrderRoute, /) -> tuple[SyntheticEvent, ...]: ...


@dataclass(frozen=True, slots=True)
class _Registration:
    view: ProviderView
    adapter: PaymentAdapter


class PaymentRegistry:
    """In-memory registry for already-integrated adapters and their routing policy."""

    def __init__(self) -> None:
        self._providers: dict[str, _Registration] = {}
        self._lock = Lock()

    def register(self, spec: ProviderSpec, adapter: PaymentAdapter) -> None:
        """Register exactly once per provider ID. Newly registered providers start disabled."""
        with self._lock:
            if spec.provider_id in self._providers:
                raise BillingError(ErrorCode.DUPLICATE_PROVIDER)
            self._providers[spec.provider_id] = _Registration(
                ProviderView(spec, RoutingPolicy()), adapter
            )

    def configure(self, provider_id: str, policy: RoutingPolicy) -> None:
        """Replace policy for a registered provider from a trusted caller."""
        with self._lock:
            entry = self._get(provider_id)
            if (
                type(policy.display_order) is not int
                or policy.display_order < 0
                or not isinstance(policy.state, ProviderState)
                or not policy.allowed_routes <= entry.view.spec.supported_routes
                or (policy.state is ProviderState.ENABLED and not policy.allowed_routes)
            ):
                raise BillingError(ErrorCode.INVALID_POLICY)
            self._providers[provider_id] = replace(entry, view=replace(entry.view, policy=policy))

    def eligible(self, route: Route) -> tuple[ProviderView, ...]:
        """List enabled providers for an exact channel/currency pair in display order."""
        with self._lock:
            views = tuple(entry.view for entry in self._providers.values())
        return tuple(
            sorted(
                (view for view in views if self._accepts(view, route)),
                key=lambda view: (view.policy.display_order, view.spec.provider_id),
            )
        )

    def select_for_new(self, provider_id: str, route: Route) -> ProviderView:
        """Check an explicit preference against current policy without creating an order."""
        view = self.historical(provider_id)
        if view.policy.state is not ProviderState.ENABLED:
            raise BillingError(ErrorCode.PROVIDER_UNAVAILABLE)
        if not self._accepts(view, route):
            raise BillingError(ErrorCode.ROUTE_INELIGIBLE)
        return view

    def historical(self, provider_id: str) -> ProviderView:
        """Discover capabilities for a stored provider ID in any routing state."""
        with self._lock:
            return self._get(provider_id).view

    def reconcile(self, order: StoredOrderRoute) -> tuple[SyntheticEvent, ...]:
        """Read fixture observations from the original provider without changing state."""
        with self._lock:
            entry = self._get(order.provider_id)
        if Capability.RECONCILIATION not in entry.view.spec.capabilities:
            raise BillingError(ErrorCode.CAPABILITY_UNAVAILABLE)

        try:
            events = entry.adapter.read_events(order)
        except Exception:
            # Drop raw adapter diagnostics before raising outside the exception context.
            pass
        else:
            if not isinstance(events, tuple) or any(
                not isinstance(event, SyntheticEvent) or event.source != order for event in events
            ):
                raise BillingError(ErrorCode.INVALID_ADAPTER_RESPONSE)
            return events
        raise BillingError(ErrorCode.ADAPTER_UNAVAILABLE)

    def _get(self, provider_id: str) -> _Registration:
        entry = self._providers.get(provider_id)
        if entry is None:
            raise BillingError(ErrorCode.UNKNOWN_PROVIDER)
        return entry

    @staticmethod
    def _accepts(view: ProviderView, route: Route) -> bool:
        return view.policy.state is ProviderState.ENABLED and route in view.policy.allowed_routes
