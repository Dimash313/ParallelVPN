"""Read-only device facts for the injected offline bot."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from parallel_bot.fixtures import DEVICE_SLOTS
from parallel_bot.subscription import FUTURE_SKEW, is_utc


class DevicePlatform(StrEnum):
    ANDROID = "Android"
    IOS = "iOS"
    WINDOWS = "Windows"
    MACOS = "macOS"
    LINUX = "Linux"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class RegisteredDevice:
    fixture_id: int
    platform: DevicePlatform
    registered_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class DeviceInventory:
    period_id: str
    entries: tuple[RegisteredDevice, ...]
    reserved_slots: int | None = None
    observed_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class DeviceSnapshot:
    chat_id: int
    as_of: datetime
    period_id: str | None = None
    capacity: int | None = None
    inventory: DeviceInventory | None = None

    @property
    def occupied(self) -> int | None:
        inventory = self.inventory
        if inventory is None or inventory.reserved_slots is None:
            return None
        return len(inventory.entries) + inventory.reserved_slots


class DeviceSource(Protocol):
    async def read_devices(self, chat_id: int, /) -> DeviceSnapshot: ...


def valid_devices(snapshot: DeviceSnapshot, chat_id: int, expected_period: str | None) -> bool:
    if (
        type(snapshot.chat_id) is not int
        or snapshot.chat_id != chat_id
        or not is_utc(snapshot.as_of)
    ):
        return False
    period, capacity, inventory = snapshot.period_id, snapshot.capacity, snapshot.inventory
    if period is None:
        return capacity is None and inventory is None
    if type(period) is not str or not 1 <= len(period) <= 64 or not period.isprintable():
        return False
    if not period.strip() or (expected_period is not None and period != expected_period):
        return False
    if capacity is not None and (type(capacity) is not int or capacity not in DEVICE_SLOTS):
        return False
    if inventory is None:
        return True
    if (
        not isinstance(inventory, DeviceInventory)
        or type(inventory.period_id) is not str
        or inventory.period_id != period
        or type(inventory.entries) is not tuple
        or len(inventory.entries) > DEVICE_SLOTS[-1]
    ):
        return False

    observed_at = inventory.observed_at
    if observed_at is not None and (
        not is_utc(observed_at) or observed_at - snapshot.as_of > FUTURE_SKEW
    ):
        return False
    reference_time = observed_at if observed_at is not None else snapshot.as_of
    ids: set[int] = set()
    for device in inventory.entries:
        if (
            not isinstance(device, RegisteredDevice)
            or type(device.fixture_id) is not int
            or device.fixture_id not in DEVICE_SLOTS
            or device.fixture_id in ids
            or not isinstance(device.platform, DevicePlatform)
            or (
                device.registered_at is not None
                and (not is_utc(device.registered_at) or device.registered_at > reference_time)
            )
        ):
            return False
        ids.add(device.fixture_id)

    reserved = inventory.reserved_slots
    if reserved is not None and (
        type(reserved) is not int or not 0 <= reserved <= DEVICE_SLOTS[-1]
    ):
        return False
    limit = capacity if capacity is not None else DEVICE_SLOTS[-1]
    return len(ids) + (reserved if reserved is not None else 0) <= limit
