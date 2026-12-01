"""Synthetic migrations require a connection supplied by the local test harness."""

from alembic import context
from sqlalchemy.engine import Connection

connection = context.config.attributes.get("connection")
if not isinstance(connection, Connection) or connection.dialect.name != "postgresql":
    raise RuntimeError("Supply a PostgreSQL connection from the synthetic test harness")

context.configure(connection=connection, transactional_ddl=True)
with context.begin_transaction():
    context.run_migrations()
