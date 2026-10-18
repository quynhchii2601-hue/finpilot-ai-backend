"""Add retry, lease, and dead-letter state to the encrypted mail outbox."""

import sqlalchemy as sa
from alembic import op

revision = "0007_email_delivery_state"
down_revision = "0006_onboarding_automation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_outbox", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("email_outbox", sa.Column("available_at", sa.DateTime(timezone=True)))
    op.add_column("email_outbox", sa.Column("locked_at", sa.DateTime(timezone=True)))
    op.add_column("email_outbox", sa.Column("dead_lettered_at", sa.DateTime(timezone=True)))
    op.add_column("email_outbox", sa.Column("last_error", sa.String(length=64)))
    op.create_index(
        "ix_email_outbox_delivery_ready",
        "email_outbox",
        ["sent_at", "dead_lettered_at", "available_at", "locked_at", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_email_outbox_delivery_ready", table_name="email_outbox")
    op.drop_column("email_outbox", "last_error")
    op.drop_column("email_outbox", "dead_lettered_at")
    op.drop_column("email_outbox", "locked_at")
    op.drop_column("email_outbox", "available_at")
    op.drop_column("email_outbox", "attempts")
