"""Read-only payment history facts for the injected offline bot."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from parallel_bot.subscription import is_utc

MAX_PAYMENT_RECORDS = 10  # Keep the complete fixture list within one Telegram message.
MAX_MINOR_UNITS = 2**63 - 1


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"
    DISPUTED = "disputed"
    REVERSED = "reversed"


class SampleCurrency(StrEnum):
    RUB = "RUB"
    USD = "USD"
    EUR = "EUR"
    JPY = "JPY"


_SAMPLE_EXPONENTS = {
    SampleCurrency.RUB: 2,
    SampleCurrency.USD: 2,
    SampleCurrency.EUR: 2,
    SampleCurrency.JPY: 0,
}


@dataclass(frozen=True, slots=True)
class SampleAmount:
    minor_units: int
    currency: SampleCurrency
    exponent: int


@dataclass(frozen=True, slots=True)
class PaymentRecord:
    fixture_id: str
    recorded_at: datetime
    status: PaymentStatus
    sample_amount: SampleAmount | None = None


@dataclass(frozen=True, slots=True)
class PaymentHistory:
    chat_id: int
    as_of: datetime
    records: tuple[PaymentRecord, ...] | None = None


class PaymentHistorySource(Protocol):
    async def read_payment_history(self, chat_id: int, /) -> PaymentHistory: ...


def _valid_sample_amount(value: object) -> bool:
    return (
        isinstance(value, SampleAmount)
        and isinstance(value.currency, SampleCurrency)
        and type(value.exponent) is int
        and value.exponent == _SAMPLE_EXPONENTS[value.currency]
        and type(value.minor_units) is int
        and 0 <= value.minor_units <= MAX_MINOR_UNITS
    )


def valid_payment_history(history: PaymentHistory, chat_id: int) -> bool:
    if type(history.chat_id) is not int or history.chat_id != chat_id or not is_utc(history.as_of):
        return False
    records = history.records
    if records is None:
        return True
    if type(records) is not tuple or len(records) > MAX_PAYMENT_RECORDS:
        return False

    ids: set[str] = set()
    for record in records:
        if not isinstance(record, PaymentRecord):
            return False
        fixture_id = record.fixture_id
        if (
            type(fixture_id) is not str
            or not 1 <= len(fixture_id) <= 64
            or not fixture_id.isascii()
            or not fixture_id.replace("-", "").replace("_", "").isalnum()
            or fixture_id in ids
            or not isinstance(record.status, PaymentStatus)
            or not is_utc(record.recorded_at)
            or record.recorded_at > history.as_of
            or (record.sample_amount is not None and not _valid_sample_amount(record.sample_amount))
        ):
            return False
        ids.add(fixture_id)
    return True
