"""Exercise real migrations and PostgreSQL transactions with integer-only fixtures."""

import signal
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from typing import Literal

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError

from backend import conftest as harness

TABLE = "synthetic_transaction_probe"
REVISION = "0001_synthetic_probe"
MIGRATIONS = Path(__file__).resolve().parents[2] / "services" / "api" / "migrations"
INSERT = text(f"INSERT INTO {TABLE} (probe_id, value) VALUES (:probe_id, :value)")
VALUES = text(f"SELECT value FROM {TABLE} ORDER BY probe_id")


def migrate(connection: Connection, target: Literal["head", "base"], cluster: Path | None) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    if cluster is not None:
        config.attributes["disposable_cluster"] = cluster
    if target == "head":
        command.upgrade(config, target)
    else:
        command.downgrade(config, target)


@pytest.fixture
def migrated(database: Engine, postgres_socket: Path) -> Engine:
    with database.begin() as connection:
        migrate(connection, "head", postgres_socket)
    return database


def test_database_is_socket_only(database: Engine) -> None:
    with database.connect() as connection:
        assert connection.execute(text("SHOW listen_addresses")).scalar_one() == ""
        assert connection.execute(text("SELECT inet_server_addr() IS NULL")).scalar_one() is True


def test_upgrade_twice_downgrade_and_reapply(database: Engine, postgres_socket: Path) -> None:
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        migrate(connection, "head", postgres_socket)
        connection.execute(INSERT, {"probe_id": 1, "value": 7})
    with database.begin() as connection:
        migrate(connection, "head", postgres_socket)
        assert connection.execute(VALUES).scalar_one() == 7
        assert MigrationContext.configure(connection).get_current_revision() == REVISION
        migrate(connection, "base", postgres_socket)
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        assert MigrationContext.configure(connection).get_current_revision() is None
        migrate(connection, "head", postgres_socket)
        assert connection.execute(VALUES).all() == []
        assert MigrationContext.configure(connection).get_current_revision() == REVISION


def test_migration_ddl_and_revision_roll_back_together(
    database: Engine, postgres_socket: Path
) -> None:
    with pytest.raises(IntegrityError) as failure, database.begin() as connection:
        migrate(connection, "head", postgres_socket)
        connection.execute(INSERT, {"probe_id": 1, "value": -1})
    assert isinstance(failure.value.orig, psycopg.errors.CheckViolation)
    with database.begin() as connection:
        assert not inspect(connection).has_table(TABLE)
        assert not inspect(connection).has_table("alembic_version")
        migrate(connection, "head", postgres_socket)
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


GUARD_ERROR = "Synthetic migrations require the disposable PostgreSQL test cluster"


def test_guard_rejects_other_dialect_without_sql() -> None:
    engine = create_engine("sqlite://")

    def reject_sql(*args: object) -> None:
        pytest.fail("An invalid migration target must be rejected before SQL")

    event.listen(engine, "before_cursor_execute", reject_sql)
    try:
        with engine.begin() as connection, pytest.raises(RuntimeError, match=GUARD_ERROR):
            migrate(connection, "head", Path("/tmp/pvpg-example1"))
    finally:
        engine.dispose()


def test_guard_rejects_missing_disposable_context(database: Engine) -> None:
    with database.begin() as connection:
        with pytest.raises(RuntimeError, match=GUARD_ERROR):
            migrate(connection, "head", None)
        assert not inspect(connection).has_table(TABLE)
        assert not inspect(connection).has_table("alembic_version")


def test_guard_rejects_connection_to_a_different_socket_before_sql(
    database: Engine, postgres_socket: Path
) -> None:
    def reject_sql(*args: object) -> None:
        pytest.fail("A connection to a different socket must be rejected before SQL")

    # Use the real disposable connection and declare another private directory as its target.
    with TemporaryDirectory(prefix="pvpg-", dir="/tmp") as directory:
        other = Path(directory)
        marker = "disposable-cluster"
        (other / marker).write_bytes((postgres_socket / marker).read_bytes())
        with database.begin() as connection:
            event.listen(connection, "before_cursor_execute", reject_sql)
            try:
                with pytest.raises(RuntimeError, match=GUARD_ERROR):
                    migrate(connection, "head", other)
            finally:
                event.remove(connection, "before_cursor_execute", reject_sql)
            assert not inspect(connection).has_table(TABLE)


def test_guard_rejects_non_probe_database_in_the_same_cluster(
    database: Engine, postgres_socket: Path
) -> None:
    other = create_engine(database.url.set(database="postgres"))
    try:
        with other.begin() as connection:
            with pytest.raises(RuntimeError, match=GUARD_ERROR):
                migrate(connection, "head", postgres_socket)
            assert not inspect(connection).has_table(TABLE)
            assert not inspect(connection).has_table("alembic_version")
    finally:
        other.dispose()


def test_guard_rejects_marker_mismatch_without_downgrading(
    migrated: Engine, postgres_socket: Path
) -> None:
    marker = postgres_socket / "disposable-cluster"
    correct = marker.read_text(encoding="ascii")
    wrong = ("1" if correct[0] == "0" else "0") + correct[1:]
    try:
        marker.write_text(wrong, encoding="ascii")
        with migrated.begin() as connection:
            with pytest.raises(RuntimeError, match=GUARD_ERROR):
                migrate(connection, "base", postgres_socket)
            assert inspect(connection).has_table(TABLE)
            assert MigrationContext.configure(connection).get_current_revision() == REVISION
    finally:
        marker.write_text(correct, encoding="ascii")


def test_guard_rejects_missing_transaction_and_autocommit(
    database: Engine, postgres_socket: Path
) -> None:
    with database.connect() as connection:
        with pytest.raises(RuntimeError, match=GUARD_ERROR):
            migrate(connection, "head", postgres_socket)
    with database.execution_options(isolation_level="AUTOCOMMIT").begin() as connection:
        with pytest.raises(RuntimeError, match=GUARD_ERROR):
            migrate(connection, "head", postgres_socket)
        assert not inspect(connection).has_table(TABLE)


class FakePostmaster:
    """Stand-in for the foreground child. No real processes or sockets."""

    def __init__(self, root: Path, stop: Literal["clean", "timeout", "leftover"]) -> None:
        self.pid_file = root / "data" / "postmaster.pid"
        self.pid_file.write_text("synthetic-pid", encoding="ascii")
        self.signals: list[int] = []
        self.returncode: int | None = None
        self.stop = stop

    def poll(self) -> int | None:
        return self.returncode

    def send_signal(self, sig: int) -> None:
        self.signals.append(sig)

    def wait(self, timeout: float) -> int:
        if self.stop == "timeout":
            raise subprocess.TimeoutExpired("synthetic-postgres", timeout)
        if self.stop == "clean":
            self.pid_file.unlink()
        self.returncode = 0
        return 0


def fake_cluster(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    start_timeout: bool = False,
    stop: Literal["clean", "timeout", "leftover"] = "clean",
) -> tuple[Path, list[FakePostmaster]]:
    root = tmp_path / "synthetic-cluster"
    children: list[FakePostmaster] = []

    def make_root(**kwargs: object) -> str:
        root.mkdir(mode=0o700)
        return str(root)

    def init(*args: object, **kwargs: object) -> None:
        (root / "data").mkdir()

    def launch(*args: object, **kwargs: object) -> FakePostmaster:
        child = FakePostmaster(root, stop)
        children.append(child)
        return child

    def ready(*args: object) -> None:
        if start_timeout:
            raise TimeoutError("synthetic readiness timeout")

    monkeypatch.setattr(harness, "mkdtemp", make_root)
    monkeypatch.setattr(
        harness,
        "subprocess",
        SimpleNamespace(
            run=init,
            Popen=launch,
            STDOUT=subprocess.STDOUT,
            TimeoutExpired=subprocess.TimeoutExpired,
        ),
    )
    monkeypatch.setattr(harness, "_wait_for_postgres", ready)
    return root, children


def test_startup_timeout_stops_child_before_removing_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, children = fake_cluster(monkeypatch, tmp_path, start_timeout=True)
    with (
        pytest.raises(RuntimeError, match="startup failed: synthetic readiness timeout"),
        harness.disposable_cluster("fake-initdb", "fake-postgres"),
    ):
        pytest.fail("An unready cluster must not be yielded")

    (child,) = children
    assert child.signals == [signal.SIGINT]
    assert child.poll() == 0
    assert not root.exists()


@pytest.mark.parametrize("stop", ["timeout", "leftover"])
def test_unconfirmed_shutdown_keeps_cluster_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stop: Literal["timeout", "leftover"]
) -> None:
    root, children = fake_cluster(monkeypatch, tmp_path, stop=stop)
    with pytest.raises(RuntimeError, match="stop not confirmed; retained test cluster") as failure:
        with harness.disposable_cluster("fake-initdb", "fake-postgres") as cluster:
            assert cluster == root

    (child,) = children
    assert child.signals == [signal.SIGINT]
    assert str(root) in str(failure.value)
    assert child.pid_file.is_file()
    assert (root / "postgres.log").is_file()
