"""Replaceable display fixtures for the synthetic bot harness."""

from dataclasses import dataclass
from typing import Protocol

TERMS = (30, 90, 180, 360)
DEVICE_SLOTS = tuple(range(1, 11))
REFERRAL_LINK = "https://example.invalid/invite/pv-demo"


@dataclass(frozen=True, slots=True)
class Selection:
    days: int = TERMS[0]
    devices: int = DEVICE_SLOTS[0]


@dataclass(frozen=True, slots=True)
class Quote:
    selection: Selection
    price: str | None = None
    traffic: str | None = None


def valid_quote(quote: Quote, selection: Selection) -> bool:
    return quote.selection == selection and all(
        value is None
        or (
            isinstance(value, str)
            and len(value) <= 80
            and value.isprintable()
            and bool(value.strip())
        )
        for value in (quote.price, quote.traffic)
    )


class QuoteUnavailable(Exception):
    """The display adapter could not supply a quote."""


class QuoteSource(Protocol):
    async def read_quote(self, selection: Selection, /) -> Quote: ...


class FixtureSource:
    def __init__(self, *, sample_quote: bool = False) -> None:
        self._sample_quote = sample_quote

    async def read_quote(self, selection: Selection) -> Quote:
        if self._sample_quote and selection == Selection(90, 3):
            return Quote(selection, price="56.78 USD", traffic="123 GB")
        return Quote(selection)
