"""Add versioned accounting configuration and draft opening-balance foundation."""

import sqlalchemy as sa
from alembic import op

revision = "0008_accounting_opening"
down_revision = "0007_email_delivery_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "onboarding_progress",
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("email_outbox", sa.Column("last_attempt_at", sa.DateTime(timezone=True)))
    op.add_column("email_outbox", sa.Column("first_attempt_at", sa.DateTime(timezone=True)))
    op.add_column("email_outbox", sa.Column("provider_message_id", sa.String(length=128)))

    op.create_table(
        "accounting_catalog_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalog_type", sa.String(length=32), nullable=False),
        sa.Column("jurisdiction", sa.String(length=2), server_default="VN", nullable=False),
        sa.Column("regime_code", sa.String(length=64), server_default="", nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "approval_status",
            sa.String(length=32),
            server_default="PENDING_BUSINESS_APPROVAL",
            nullable=False,
        ),
        sa.Column("schema_json", sa.Text(), server_default="{}", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "catalog_type IN ('CHART_OF_ACCOUNTS', 'REPORT_TEMPLATES')",
            name="ck_accounting_catalog_type",
        ),
        sa.CheckConstraint(
            "approval_status IN ('PENDING_BUSINESS_APPROVAL', 'APPROVED', 'REJECTED')",
            name="ck_accounting_catalog_approval",
        ),
        sa.CheckConstraint("version > 0", name="ck_accounting_catalog_positive_version"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "catalog_type",
            "jurisdiction",
            "regime_code",
            "version",
            name="uq_accounting_catalog_version",
        ),
    )
    op.create_table(
        "accounting_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="DRAFT", nullable=False),
        sa.Column(
            "approval_status",
            sa.String(length=32),
            server_default="PENDING_BUSINESS_APPROVAL",
            nullable=False,
        ),
        sa.Column("jurisdiction", sa.String(length=2), server_default="VN", nullable=False),
        sa.Column("regime_code", sa.String(length=64)),
        sa.Column("chart_of_accounts_version_id", sa.Uuid()),
        sa.Column("report_template_version_id", sa.Uuid()),
        sa.Column("base_currency", sa.String(length=3), server_default="VND", nullable=False),
        sa.Column("currency_scale", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rounding_rule_code", sa.String(length=64)),
        sa.Column(
            "rounding_approval_status",
            sa.String(length=32),
            server_default="PENDING_BUSINESS_APPROVAL",
            nullable=False,
        ),
        sa.Column("fiscal_year_start_month", sa.Integer()),
        sa.Column("fiscal_year_start_day", sa.Integer()),
        sa.Column("effective_from", sa.Date()),
        sa.Column("approved_by_user_id", sa.Uuid()),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version > 0", name="ck_accounting_config_positive_version"),
        sa.CheckConstraint(
            "approval_status IN ('PENDING_BUSINESS_APPROVAL', 'APPROVED', 'REJECTED')",
            name="ck_accounting_config_approval_status",
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')", name="ck_accounting_config_status"
        ),
        sa.CheckConstraint("length(base_currency) = 3", name="ck_accounting_config_currency"),
        sa.CheckConstraint(
            "currency_scale BETWEEN 0 AND 6", name="ck_accounting_config_currency_scale"
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["chart_of_accounts_version_id"], ["accounting_catalog_versions.id"]
        ),
        sa.ForeignKeyConstraint(["report_template_version_id"], ["accounting_catalog_versions.id"]),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "version", name="uq_accounting_config_business_version"),
        sa.UniqueConstraint("id", "business_id", name="uq_accounting_config_id_business"),
    )
    op.create_table(
        "fiscal_periods",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=8), server_default="OPEN", nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('OPEN', 'LOCKED', 'CLOSED')", name="ck_fiscal_period_status"
        ),
        sa.CheckConstraint("end_date >= start_date", name="ck_fiscal_period_date_range"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["configuration_id", "business_id"],
            ["accounting_configurations.id", "accounting_configurations.business_id"],
            name="fk_fiscal_period_config_same_business",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "code", name="uq_fiscal_period_business_code"),
        sa.UniqueConstraint("id", "business_id", name="uq_fiscal_period_id_business"),
    )
    op.create_index("ix_fiscal_period_business_status", "fiscal_periods", ["business_id", "status"])
    op.create_table(
        "opening_balance_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid()),
        sa.Column("fiscal_period_id", sa.Uuid()),
        sa.Column("scope_key", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="DRAFT", nullable=False),
        sa.Column("source_filename", sa.String(length=255)),
        sa.Column("currency", sa.String(length=3), server_default="VND", nullable=False),
        sa.Column("debit_total", sa.Numeric(20, 4), server_default="0", nullable=False),
        sa.Column("credit_total", sa.Numeric(20, 4), server_default="0", nullable=False),
        sa.Column("zero_balance_confirmed_by_user_id", sa.Uuid()),
        sa.Column("zero_balance_confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version > 0", name="ck_opening_batch_positive_version"),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'PENDING_VALIDATION', 'VALIDATED', "
            "'ZERO_PENDING_POSTING', 'POSTED')",
            name="ck_opening_batch_status",
        ),
        sa.CheckConstraint(
            "debit_total >= 0 AND credit_total >= 0", name="ck_opening_batch_totals"
        ),
        sa.CheckConstraint("length(currency) = 3", name="ck_opening_batch_currency"),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["configuration_id", "business_id"],
            ["accounting_configurations.id", "accounting_configurations.business_id"],
            name="fk_opening_batch_config_same_business",
        ),
        sa.ForeignKeyConstraint(
            ["fiscal_period_id", "business_id"],
            ["fiscal_periods.id", "fiscal_periods.business_id"],
            name="fk_opening_batch_period_same_business",
        ),
        sa.ForeignKeyConstraint(["zero_balance_confirmed_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "scope_key", name="uq_opening_batch_business_scope"),
        sa.UniqueConstraint("id", "business_id", name="uq_opening_batch_id_business"),
    )
    op.create_index(
        "ix_opening_batches_business_status", "opening_balance_batches", ["business_id", "status"]
    )
    op.create_table(
        "opening_balance_lines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("account_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=500)),
        sa.Column("debit", sa.Numeric(20, 4), server_default="0", nullable=False),
        sa.Column("credit", sa.Numeric(20, 4), server_default="0", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="VND", nullable=False),
        sa.Column("raw_row_json", sa.Text(), server_default="{}", nullable=False),
        sa.CheckConstraint("debit >= 0 AND credit >= 0", name="ck_opening_line_nonnegative"),
        sa.CheckConstraint("debit = 0 OR credit = 0", name="ck_opening_line_one_side"),
        sa.CheckConstraint("length(currency) = 3", name="ck_opening_line_currency"),
        sa.CheckConstraint("line_number > 0", name="ck_opening_line_number_positive"),
        sa.ForeignKeyConstraint(["batch_id"], ["opening_balance_batches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_opening_balance_lines_batch", "opening_balance_lines", ["batch_id", "line_number"]
    )


def downgrade() -> None:
    op.drop_index("ix_opening_balance_lines_batch", table_name="opening_balance_lines")
    op.drop_table("opening_balance_lines")
    op.drop_index("ix_opening_batches_business_status", table_name="opening_balance_batches")
    op.drop_table("opening_balance_batches")
    op.drop_index("ix_fiscal_period_business_status", table_name="fiscal_periods")
    op.drop_table("fiscal_periods")
    op.drop_table("accounting_configurations")
    op.drop_table("accounting_catalog_versions")
    op.drop_column("email_outbox", "provider_message_id")
    op.drop_column("email_outbox", "last_attempt_at")
    op.drop_column("email_outbox", "first_attempt_at")
    op.drop_column("onboarding_progress", "version")
