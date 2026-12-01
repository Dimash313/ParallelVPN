"""Exercise real migrations and PostgreSQL transactions with integer-only fixtures."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import Literal

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError

TABLE = "synthetic_transaction_probe"
REVISION = "0001_synthetic_probe"
MIGRATIONS = Path(__file__).resolve().parents[2] / "services" / "api" / "migrations"
INSERT = text(f"INSERT INTO {TABLE} (probe_id, value) VALUES (:probe_id, :value)")
VALUES = text(f"SELECT value FROM {TABLE} ORDER BY probe_id")


def migrate(connection: Connection, target: Literal["head", "base"]) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    if target == "head":
        command.upgrade(config, target)
    else:
        command.downgrade(config, target)


@pytest.fixture
def migrated(database: Engine) -> Engine:
    with database.begin() as connection:
        migrate(connection, "head")
    return database


def test_database_is_socket_only(database: Engine) -> None:
    with database.connect() as connection:
        assert connection.execute(text("SHOW listen_addresses")).scalar_one() == ""
        assert connection.execute(text("SELECT inet_server_addr() IS NULL")).scalar_one() is True


def test_upgrade_twice_downgrade_and_reapply(database: Engine) -> None:
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        migrate(connection, "head")
        connection.execute(INSERT, {"probe_id": 1, "value": 7})
    with database.begin() as connection:
        migrate(connection, "head")
        assert connection.execute(VALUES).scalar_one() == 7
        assert MigrationContext.configure(connection).get_current_revision() == REVISION
        migrate(connection, "base")
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        assert MigrationContext.configure(connection).get_current_revision() is None
        migrate(connection, "head")
        assert connection.execute(VALUES).all() == []
        assert MigrationContext.configure(connection).get_current_revision() == REVISION


def test_migration_ddl_and_revision_roll_back_together(database: Engine) -> None:
    with pytest.raises(IntegrityError) as failure, database.begin() as connection:
        migrate(connection, "head")
        connection.execute(INSERT, {"probe_id": 1, "value": -1})
    assert isinstance(failure.value.orig, psycopg.errors.CheckViolation)
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        assert not inspect(connection).has_table("alembic_version")
        migrate(connection, "head")
        assert MigrationContext.configure(connection).get_current_revision() == REVISION


def test_failed_second_write_rolls_back_first_without_hiding_commits(migrated: Engine) -> None:
    with migrated.begin() as connection:
        connection.execute(INSERT, {"probe_id": 1, "value": 7})

    with pytest.raises(IntegrityError) as failure, migrated.begin() as writer:
        writer.execute(INSERT, {"probe_id": 2, "value": 9})
        with migrated.connect() as reader:
            assert reader.execute(VALUES).scalars().all() == [7]
        writer.execute(INSERT, {"probe_id": 3, "value": -1})

    assert isinstance(failure.value.orig, psycopg.errors.CheckViolation)
    with migrated.connect() as reader:
        assert reader.execute(VALUES).scalars().all() == [7]


def test_concurrent_duplicate_writes_commit_only_one_row(migrated: Engine) -> None:
    ready = Barrier(2, timeout=5)

    def insert(value: int) -> bool:
        try:
            with migrated.begin() as connection:
                connection.execute(text("SELECT 1"))
                ready.wait()
                connection.execute(INSERT, {"probe_id": 1, "value": value})
        except IntegrityError as error:
            assert isinstance(error.orig, psycopg.errors.UniqueViolation)
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(insert, [11, 22]))
    assert outcomes.count(True) == 1
    with migrated.connect() as reader:
        assert reader.execute(VALUES).scalar_one() == (11 if outcomes[0] else 22)
