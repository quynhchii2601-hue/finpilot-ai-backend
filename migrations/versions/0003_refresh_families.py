"""Add refresh token family identifiers for rotation and reuse revocation."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("refresh_family_id", sa.Uuid(), nullable=True))
        batch.create_unique_constraint("uq_sessions_replaced_by_id", ["replaced_by_id"])
    op.execute("UPDATE sessions SET refresh_family_id = id WHERE refresh_family_id IS NULL")
    with op.batch_alter_table("sessions") as batch:
        batch.alter_column("refresh_family_id", nullable=False)
    op.create_index("ix_sessions_refresh_family_id", "sessions", ["refresh_family_id"])


def downgrade() -> None:
    op.drop_index("ix_sessions_refresh_family_id", table_name="sessions")
    with op.batch_alter_table("sessions") as batch:
        batch.drop_constraint("uq_sessions_replaced_by_id", type_="unique")
        batch.drop_column("refresh_family_id")
