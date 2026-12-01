"""Add a disposable probe table for tests of PostgreSQL transaction semantics."""

import sqlalchemy as sa
from alembic import op

revision = "0001_synthetic_probe"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "synthetic_transaction_probe",
        sa.Column("probe_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.CheckConstraint("value >= 0", name="nonnegative_probe_value"),
    )


def downgrade() -> None:
    op.drop_table("synthetic_transaction_probe")
