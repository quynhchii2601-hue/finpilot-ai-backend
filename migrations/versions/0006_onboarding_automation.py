"""Persist onboarding drafts and automation mode consent history."""

import sqlalchemy as sa
from alembic import op

revision = "0006_onboarding_automation"
down_revision = "0005_mfa_step_up"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "automation_settings",
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.String(length=24), nullable=False),
        sa.Column("auto_post_enabled", sa.Boolean(), nullable=False),
        sa.Column("consented_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_version", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')", name="ck_automation_settings_mode"
        ),
        sa.CheckConstraint(
            "auto_post_enabled = false OR mode = 'FULL_AUTO'",
            name="ck_automation_settings_enabled_mode",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["consented_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("business_id"),
    )
    op.create_table(
        "automation_mode_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("previous_mode", sa.String(length=24), nullable=True),
        sa.Column("new_mode", sa.String(length=24), nullable=False),
        sa.Column("consent_version", sa.String(length=64), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_mode IS NULL OR previous_mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')",
            name="ck_automation_history_previous_mode",
        ),
        sa.CheckConstraint(
            "new_mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')",
            name="ck_automation_history_new_mode",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_automation_mode_history_business_changed",
        "automation_mode_history",
        ["business_id", "changed_at"],
    )
    op.get_bind().execute(
        sa.text(
            "INSERT INTO automation_settings "
            "(business_id, mode, auto_post_enabled, updated_at) "
            "SELECT id, 'HUMAN_IN_THE_LOOP', false, CURRENT_TIMESTAMP FROM businesses"
        )
    )


def downgrade() -> None:
    op.drop_index(
        "ix_automation_mode_history_business_changed", table_name="automation_mode_history"
    )
    op.drop_table("automation_mode_history")
    op.drop_table("automation_settings")
