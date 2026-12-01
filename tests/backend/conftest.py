"""Spin up a private PostgreSQL cluster and discard it after the integration suite."""

import os
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine


@pytest.fixture(scope="session")
def postgres_socket() -> Iterator[Path]:
    # Discard inherited libpq settings, including PGSERVICE, PGHOSTADDR and PGOPTIONS.
    with (
        pytest.MonkeyPatch.context() as env,
        tempfile.TemporaryDirectory(prefix="pvpg-", dir="/tmp") as directory,
    ):
        for key in tuple(os.environ):
            if key.startswith("PG"):
                env.delenv(key)
        pg_bin = os.environ.get("PARALLEL_PG_BIN")
        initdb = shutil.which("initdb", path=pg_bin)
        pg_ctl = shutil.which("pg_ctl", path=pg_bin)
        if not initdb or not pg_ctl:
            pytest.fail("Install PostgreSQL and add its bin directory to PATH or PARALLEL_PG_BIN")

        root = Path(directory)
        data = root / "data"
        log = root / "postgres.log"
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
        options = shlex.join(
            [
                "-p",
                "5432",
                "-c",
                "listen_addresses=",
                "-c",
                f"unix_socket_directories={root}",
                "-c",
                "unix_socket_permissions=0700",
            ]
        )
        try:
            start = subprocess.run(
                [pg_ctl, "start", "-D", str(data), "-l", str(log), "-o", options, "-w", "-t", "15"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if start.returncode:
                server_log = log.read_text() if log.exists() else "No PostgreSQL log created"
                pytest.fail(f"PostgreSQL startup failed: {start.stderr}\n{server_log}")
            yield root
        finally:
            if (data / "postmaster.pid").exists():
                subprocess.run(
                    [pg_ctl, "stop", "-D", str(data), "-m", "immediate", "-w", "-t", "15"],
                    check=True,
                    timeout=20,
                )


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
