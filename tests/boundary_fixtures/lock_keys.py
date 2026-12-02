"""Standalone fixtures for a candidate advisory lock encoding and collision behavior."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from queue import Queue
from uuid import UUID

import pytest
from backend.conftest import database as database
from backend.conftest import postgres_socket as postgres_socket
from backend.identity_transaction_support import backend_pid, wait_for_blocker
from sqlalchemy import text
from sqlalchemy.engine import Engine

SUBJECT_FAMILY = 230
ACCOUNT_FAMILY = 231
ENVIRONMENT = 7
ACCOUNT_A = UUID("00000000-0000-4000-8000-00000000002a")
ACCOUNT_B = UUID("00000000-0000-4000-8000-00000000002b")
LOCK = text("SELECT pg_catalog.pg_advisory_xact_lock(:family, :slot)")
INSERT_FULL_KEY = text("INSERT INTO fixture_subjects (full_key) VALUES (:full_key)")
FULL_KEYS = text("SELECT full_key FROM fixture_subjects ORDER BY full_key")


def _unsigned(value: int, width: int) -> bytes:
    if type(value) is not int or not 0 <= value < 1 << (8 * width):
        raise ValueError("expected an unsigned integer of the specified width")
    return value.to_bytes(width, "big")


def _wire(family: int, fields: tuple[tuple[int, bytes], ...]) -> bytes:
    header = b"PVLK\x01" + family.to_bytes(4, "big", signed=True) + _unsigned(len(fields), 1)
    return header + b"".join(
        _unsigned(tag, 1) + _unsigned(len(value), 2) + value for tag, value in fields
    )


def _subject_key(environment: int, subject: int) -> bytes:
    return _wire(SUBJECT_FAMILY, ((4, _unsigned(environment, 2)), (2, _unsigned(subject, 8))))


def _account_key(environment: int, account: UUID) -> bytes:
    return _wire(ACCOUNT_FAMILY, ((4, _unsigned(environment, 2)), (1, account.bytes)))


def _lock_tuple(family: int, digest: bytes) -> tuple[int, int]:
    return family, int.from_bytes(digest[:4], "big", signed=True)


@pytest.mark.parametrize(
    ("family", "encoded", "expected_wire", "expected_slot"),
    [
        (
            SUBJECT_FAMILY,
            _subject_key(ENVIRONMENT, 101),
            "50564c4b01000000e60204000200070200080000000000000065",
            -252287840,
        ),
        (
            ACCOUNT_FAMILY,
            _account_key(ENVIRONMENT, ACCOUNT_A),
            "50564c4b01000000e70204000200070100100000000000004000800000000000002a",
            1126335330,
        ),
    ],
    ids=["signed-negative-subject", "signed-positive-account"],
)
def test_canonical_wire_vector(
    family: int, encoded: bytes, expected_wire: str, expected_slot: int
) -> None:
    assert encoded.hex() == expected_wire
    assert _lock_tuple(family, sha256(encoded).digest()) == (family, expected_slot)


@pytest.mark.parametrize("subject", [True, -1, 1 << 64], ids=["bool", "negative", "overflow"])
def test_reject_invalid_numeric_subject(subject: int) -> None:
    with pytest.raises(ValueError, match="unsigned integer"):
        _subject_key(ENVIRONMENT, subject)


def test_deduplicate_and_sort_actual_signed_tuples() -> None:
    minimum = _lock_tuple(ACCOUNT_FAMILY, b"\x80\0\0\0" + bytes(28))
    minus_one = _lock_tuple(ACCOUNT_FAMILY, b"\xff\xff\xff\xff" + bytes(28))
    maximum = _lock_tuple(ACCOUNT_FAMILY, b"\x7f\xff\xff\xff" + bytes(28))
    subject = _lock_tuple(SUBJECT_FAMILY, b"\x7f\xff\xff\xff" + bytes(28))

    assert sorted({maximum, minus_one, minimum, subject, maximum, minimum}) == [
        (SUBJECT_FAMILY, 2147483647),
        (ACCOUNT_FAMILY, -2147483648),
        (ACCOUNT_FAMILY, -1),
        (ACCOUNT_FAMILY, 2147483647),
    ]


def test_collision_serializes_distinct_full_keys(database: Engine) -> None:
    first_key = _account_key(ENVIRONMENT, ACCOUNT_A)
    second_key = _account_key(ENVIRONMENT, ACCOUNT_B)
    assert first_key != second_key

    # Model a shared truncated digest prefix with different full digests.
    shared_prefix = b"\xff\xff\xff\xff"
    first_tuple = _lock_tuple(ACCOUNT_FAMILY, shared_prefix + bytes(28))
    second_tuple = _lock_tuple(ACCOUNT_FAMILY, shared_prefix + bytes([1]) * 28)
    assert first_tuple == second_tuple == (ACCOUNT_FAMILY, -1)
    waiting_pids: Queue[int] = Queue(maxsize=1)

    with database.begin() as setup:
        setup.execute(text("CREATE TABLE fixture_subjects (full_key bytea PRIMARY KEY)"))

    def write_second() -> None:
        with database.begin() as second:
            waiting_pids.put_nowait(backend_pid(second))
            second.execute(LOCK, {"family": second_tuple[0], "slot": second_tuple[1]})
            second.execute(INSERT_FULL_KEY, {"full_key": second_key})

    with ThreadPoolExecutor(max_workers=1) as workers:
        with database.begin() as first, database.connect() as observer:
            first.execute(LOCK, {"family": first_tuple[0], "slot": first_tuple[1]})
            first.execute(INSERT_FULL_KEY, {"full_key": first_key})
            second = workers.submit(write_second)
            wait_for_blocker(
                observer, waiting_pid=waiting_pids.get(timeout=3), blocking_pid=backend_pid(first)
            )
            assert observer.execute(FULL_KEYS).all() == []
        second.result(timeout=5)

    with database.connect() as observer:
        assert observer.execute(FULL_KEYS).all() == [(first_key,), (second_key,)]
