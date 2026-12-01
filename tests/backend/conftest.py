"""Spin up a private PostgreSQL cluster and discard it after the integration suite."""

import os
import shutil
import signal
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine


def _binary(name: str) -> str:
    path = shutil.which(name, path=os.environ.get("PARALLEL_PG_BIN"))
    if path is None:
        pytest.fail(f"Install PostgreSQL and put {name} on PATH or in PARALLEL_PG_BIN")
    return path


def _wait_for_postgres(process: subprocess.Popen[bytes], root: Path) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("PostgreSQL exited before it was ready")
        try:
            with psycopg.connect(
                host=str(root), dbname="postgres", user="synthetic", port=5432, connect_timeout=2
            ):
                return
        except psycopg.OperationalError:
            time.sleep(0.05)
    raise TimeoutError("PostgreSQL did not become ready")


def _stop_cluster(process: subprocess.Popen[bytes], root: Path) -> None:
    error = f"PostgreSQL stop not confirmed; retained test cluster at {root}"
    try:
        if process.poll() is None:
            # SIGINT requests PostgreSQL fast shutdown and disconnects any remaining clients.
            process.send_signal(signal.SIGINT)
        process.wait(timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError(error) from None
    if (root / "data" / "postmaster.pid").exists() or (root / ".s.PGSQL.5432").exists():
        raise RuntimeError(error)


@contextmanager
def disposable_cluster(initdb: str, postgres: str) -> Iterator[Path]:
    # Do not use TemporaryDirectory: its finalizer could remove a running cluster.
    root = Path(mkdtemp(prefix="pvpg-", dir="/tmp"))
    data = root / "data"
    log = root / "postgres.log"
    cluster_id = uuid4().hex
    process: subprocess.Popen[bytes] | None = None
    launching = False
    try:
        subprocess.run(
            [
                initdb,
                "-D",
                str(data),
                "--username=synthetic",
                "--auth-local=trust",
                "--auth-host=reject",
                "--no-locale",
                "--encoding=UTF8",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        (root / "disposable-cluster").write_text(cluster_id, encoding="ascii")
        with log.open("wb") as output:
            # Hold the actual postmaster handle across startup, readiness and cleanup.
            launching = True
            try:
                process = subprocess.Popen(
                    [
                        postgres,
                        "-D",
                        str(data),
                        "-p",
                        "5432",
                        "-c",
                        "listen_addresses=",
                        "-c",
                        f"unix_socket_directories={root}",
                        "-c",
                        "unix_socket_permissions=0700",
                        "-c",
                        f"cluster_name={cluster_id}",
                    ],
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except OSError:
                # Popen reported that it could not execute the server.
                launching = False
                raise
        try:
            _wait_for_postgres(process, root)
        except (RuntimeError, TimeoutError, OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(
                f"PostgreSQL startup failed: {exc}\n{log.read_text(errors='replace')}"
            ) from exc
        yield root
    finally:
        if process is not None:
            _stop_cluster(process, root)
        elif launching:
            raise RuntimeError(f"PostgreSQL launch interrupted; retained test cluster at {root}")
        shutil.rmtree(root)


@pytest.fixture(scope="session")
def postgres_socket() -> Iterator[Path]:
    # Discard inherited libpq settings, including PGSERVICE, PGHOSTADDR and PGOPTIONS.
    with pytest.MonkeyPatch.context() as env:
        for key in tuple(os.environ):
            if key.startswith("PG"):
                env.delenv(key)
        with disposable_cluster(_binary("initdb"), _binary("postgres")) as root:
            yield root


@pytest.fixture
def database(postgres_socket: Path) -> Iterator[Engine]:
    database_name = f"probe_{uuid4().hex}"
    with psycopg.connect(
        host=str(postgres_socket),
        dbname="postgres",
        user="synthetic",
        port=5432,
        autocommit=True,
        connect_timeout=5,
    ) as admin:
        name = psycopg.sql.Identifier(database_name)
        admin.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(name))
        engine = create_engine(
            URL.create(
                "postgresql+psycopg",
                username="synthetic",
                host=str(postgres_socket),
                port=5432,
                database=database_name,
            ),
            connect_args={"connect_timeout": 5, "options": "-c statement_timeout=5000"},
        )
        try:
            yield engine
        finally:
            engine.dispose()
            admin.execute(psycopg.sql.SQL("DROP DATABASE {}").format(name))
