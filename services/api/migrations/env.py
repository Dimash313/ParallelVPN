"""Run synthetic migrations only in an explicitly identified disposable cluster."""

import os
import re
import stat
from pathlib import Path

import psycopg
from alembic import context
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError


def _disposable_connection(candidate: object, cluster: object) -> Connection:
    error = "Synthetic migrations require the disposable PostgreSQL test cluster"
    if (
        not isinstance(candidate, Connection)
        or candidate.dialect.name != "postgresql"
        or candidate.closed
        or candidate.invalidated
        or not candidate.in_transaction()
        or not isinstance(cluster, Path)
        or cluster.parent != Path("/tmp")
        or not re.fullmatch(r"pvpg-[a-z0-9_]{8}", cluster.name)
    ):
        raise RuntimeError(error)

    try:
        metadata = cluster.lstat()
        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700
        ):
            raise RuntimeError(error)
        marker = cluster / "disposable-cluster"
        if not stat.S_ISREG(marker.lstat().st_mode):
            raise RuntimeError(error)
        with marker.open(encoding="ascii") as stream:
            cluster_id = stream.read(33)
    except (OSError, UnicodeError):
        raise RuntimeError(error) from None
    if not re.fullmatch(r"[0-9a-f]{32}", cluster_id):
        raise RuntimeError(error)

    # Check the established connection, not the SQLAlchemy URL or inherited libpq defaults.
    driver = candidate.connection.driver_connection
    if not isinstance(driver, psycopg.Connection) or driver.autocommit:
        raise RuntimeError(error)
    info = driver.info
    if (
        info.host != str(cluster)
        or info.hostaddr
        or info.port != 5432
        or info.user != "synthetic"
        or not re.fullmatch(r"probe_[0-9a-f]{32}", info.dbname)
    ):
        raise RuntimeError(error)

    # The server must independently confirm the identity and isolation of this cluster.
    try:
        actual = candidate.execute(
            text(
                "SELECT pg_catalog.current_setting('cluster_name'), "
                "pg_catalog.current_setting('data_directory'), "
                "pg_catalog.current_setting('listen_addresses'), "
                "pg_catalog.current_setting('unix_socket_directories'), "
                "pg_catalog.current_setting('unix_socket_permissions'), "
                "pg_catalog.inet_server_addr() IS NULL, "
                "pg_catalog.current_database(), session_user, current_user"
            )
        ).one()
    except SQLAlchemyError:
        raise RuntimeError(error) from None
    if tuple(actual) != (
        cluster_id,
        str(cluster / "data"),
        "",
        str(cluster),
        "0700",
        True,
        info.dbname,
        "synthetic",
        "synthetic",
    ):
        raise RuntimeError(error)
    return candidate


connection = _disposable_connection(
    context.config.attributes.get("connection"),
    context.config.attributes.get("disposable_cluster"),
)
context.configure(connection=connection, transactional_ddl=True)
with context.begin_transaction():
    context.run_migrations()
