"""Local membership fixtures for the optional channel onboarding screen."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from urllib.parse import urlsplit


class Membership(StrEnum):
    MEMBER = "member"
    NOT_MEMBER = "not_member"
    PENDING = "pending"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class ChannelOnboarding:
    enabled: bool = False
    channel_url: str = "https://example.invalid/channel/parallelvpn"
    existing_customers: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        url = urlsplit(self.channel_url)
        if (
            url.scheme != "https"
            or not url.hostname
            or not url.hostname.endswith(".invalid")
            or url.username is not None
            or url.password is not None
        ):
            raise ValueError("Use a synthetic HTTPS channel URL on an .invalid domain")


class MembershipSource(Protocol):
    async def read_membership(self, user_id: int, /) -> Membership: ...


class MembershipFixtures:
    def __init__(self, states: Mapping[int, Membership] | None = None) -> None:
        self._states = dict(states or {})

    async def read_membership(self, user_id: int) -> Membership:
        return self._states.get(user_id, Membership.UNKNOWN)
