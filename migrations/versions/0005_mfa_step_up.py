"""Persist TOTP replay protection and session step-up state."""

import sqlalchemy as sa
from alembic import op

revision = "0005_mfa_step_up"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfa_last_used_step", sa.Integer(), nullable=True))
    op.add_column(
        "sessions", sa.Column("mfa_verified_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("sessions", "mfa_verified_at")
    op.drop_column("users", "mfa_last_used_step")
