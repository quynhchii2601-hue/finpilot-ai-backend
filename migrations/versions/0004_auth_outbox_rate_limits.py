"""Add encrypted email outbox and shared login rate-limit state."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_outbox",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("template", sa.String(length=48), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("payload_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_outbox_created_sent", "email_outbox", ["created_at", "sent_at"])
    op.create_table(
        "auth_rate_limits",
        sa.Column("key_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("failure_count", sa.Integer(), nullable=False),
        sa.Column("in_flight_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("blocked_until", sa.DateTime(timezone=True)),
        sa.CheckConstraint("length(key_hash) = 32", name="ck_auth_rate_limit_hash_length"),
        sa.CheckConstraint("failure_count >= 0", name="ck_auth_rate_limit_failure_count"),
        sa.PrimaryKeyConstraint("key_hash"),
    )
    op.create_index("ix_auth_rate_limits_window_started", "auth_rate_limits", ["window_started_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_rate_limits_window_started", table_name="auth_rate_limits")
    op.drop_table("auth_rate_limits")
    op.drop_index("ix_email_outbox_created_sent", table_name="email_outbox")
    op.drop_table("email_outbox")
