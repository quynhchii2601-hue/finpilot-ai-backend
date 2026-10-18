"""Accounting-engine persistence models. Money is stored only as NUMERIC/Decimal."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from finpilot_ai_backend.infrastructure.database.models import Base


class AccountingAccountModel(Base):
    __tablename__ = "accounting_accounts"
    __table_args__ = (
        UniqueConstraint("catalog_version_id", "code", name="uq_accounting_account_catalog_code"),
        UniqueConstraint("id", "catalog_version_id", name="uq_account_id_catalog"),
        CheckConstraint("length(code) BETWEEN 1 AND 64", name="ck_accounting_account_code"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    catalog_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("accounting_catalog_versions.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    attributes_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JournalEntryModel(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_journal_entry_id_business"),
        UniqueConstraint(
            "id", "business_id", "chart_version_id", name="uq_journal_entry_business_chart"
        ),
        CheckConstraint("version > 0", name="ck_journal_entry_version"),
        CheckConstraint(
            "status IN ('DRAFT', 'REVIEW_REQUIRED', 'APPROVED', 'POSTED', 'REJECTED')",
            name="ck_journal_entry_status",
        ),
        CheckConstraint(
            "posting_method IS NULL OR posting_method IN ('AUTO', 'MANUAL_APPROVAL')",
            name="ck_journal_entry_posting_method",
        ),
        CheckConstraint(
            "source_type IS NULL OR length(source_type) BETWEEN 1 AND 64",
            name="ck_journal_entry_source_type",
        ),
        Index(
            "ix_journal_entry_business_period_date",
            "business_id",
            "fiscal_period_id",
            "accounting_date",
            "id",
        ),
        Index("ix_journal_entry_business_status", "business_id", "status"),
        ForeignKeyConstraint(
            ["configuration_id", "business_id", "chart_version_id"],
            [
                "accounting_configurations.id",
                "accounting_configurations.business_id",
                "accounting_configurations.chart_of_accounts_version_id",
            ],
            name="fk_journal_entry_config_business_chart",
        ),
        ForeignKeyConstraint(
            ["fiscal_period_id", "business_id", "configuration_id"],
            ["fiscal_periods.id", "fiscal_periods.business_id", "fiscal_periods.configuration_id"],
            name="fk_journal_entry_period_business_config",
        ),
        ForeignKeyConstraint(
            ["reverses_entry_id", "business_id"],
            ["journal_entries.id", "journal_entries.business_id"],
            name="fk_journal_entry_reverses_same_business",
        ),
        ForeignKeyConstraint(["created_by_user_id"], ["users.id"]),
        ForeignKeyConstraint(["approved_by_user_id"], ["users.id"]),
        ForeignKeyConstraint(["posted_by_user_id"], ["users.id"]),
        UniqueConstraint(
            "business_id", "reverses_entry_id", name="uq_journal_entry_single_reversal"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    configuration_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    chart_version_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    fiscal_period_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    accounting_date: Mapped[date] = mapped_column(Date, nullable=False)
    memo: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="DRAFT")
    posting_method: Mapped[str | None] = mapped_column(String(24))
    source_type: Mapped[str | None] = mapped_column(String(64))
    source_id: Mapped[str | None] = mapped_column(String(128))
    operation_kind: Mapped[str | None] = mapped_column(String(64))
    allocation_key: Mapped[str | None] = mapped_column(String(128))
    reverses_entry_id: Mapped[UUID | None] = mapped_column(Uuid)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    approved_by_user_id: Mapped[UUID | None] = mapped_column(Uuid)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approval_reference: Mapped[str | None] = mapped_column(String(200))
    posted_by_user_id: Mapped[UUID | None] = mapped_column(Uuid)
    posted_by_type: Mapped[str | None] = mapped_column(String(16))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    automation_policy_version: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JournalEntryLineModel(Base):
    __tablename__ = "journal_entry_lines"
    __table_args__ = (
        UniqueConstraint("journal_entry_id", "line_number", name="uq_journal_line_number"),
        CheckConstraint("line_number > 0", name="ck_journal_line_number"),
        CheckConstraint("debit >= 0 AND credit >= 0", name="ck_journal_line_nonnegative"),
        CheckConstraint(
            "(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)",
            name="ck_journal_line_one_side",
        ),
        CheckConstraint("length(currency) = 3", name="ck_journal_line_currency"),
        Index("ix_journal_lines_entry_account", "journal_entry_id", "account_id"),
        ForeignKeyConstraint(
            ["journal_entry_id", "business_id", "chart_version_id"],
            [
                "journal_entries.id",
                "journal_entries.business_id",
                "journal_entries.chart_version_id",
            ],
            name="fk_journal_line_entry_business_chart",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["account_id", "chart_version_id"],
            ["accounting_accounts.id", "accounting_accounts.catalog_version_id"],
            name="fk_journal_line_account_chart",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    journal_entry_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    chart_version_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    debit: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    credit: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="VND")


class AccountingPostingRecordModel(Base):
    __tablename__ = "accounting_posting_records"
    __table_args__ = (
        UniqueConstraint("journal_entry_id", name="uq_posting_record_journal"),
        UniqueConstraint("opening_balance_batch_id", name="uq_posting_record_opening_batch"),
        UniqueConstraint(
            "business_id", "operation_kind", "idempotency_key", name="uq_posting_idempotency_key"
        ),
        UniqueConstraint(
            "business_id",
            "source_type",
            "source_id",
            "operation_kind",
            "allocation_key",
            name="uq_posting_semantic_source",
        ),
        CheckConstraint(
            "posting_method IN ('AUTO', 'MANUAL_APPROVAL')", name="ck_posting_record_method"
        ),
        CheckConstraint(
            "posted_by_type IN ('SYSTEM', 'USER')", name="ck_posting_record_actor_type"
        ),
        CheckConstraint(
            "(journal_entry_id IS NOT NULL OR opening_balance_batch_id IS NOT NULL) "
            "AND (opening_balance_batch_id IS NULL OR source_type = 'OPENING_BALANCE')",
            name="ck_posting_record_single_target",
        ),
        ForeignKeyConstraint(
            ["journal_entry_id", "business_id"],
            ["journal_entries.id", "journal_entries.business_id"],
            name="fk_posting_journal_same_business",
        ),
        ForeignKeyConstraint(
            ["opening_balance_batch_id", "business_id"],
            ["opening_balance_batches.id", "opening_balance_batches.business_id"],
            name="fk_posting_opening_same_business",
        ),
        ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    journal_entry_id: Mapped[UUID | None] = mapped_column(Uuid)
    opening_balance_batch_id: Mapped[UUID | None] = mapped_column(Uuid)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    operation_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    allocation_key: Mapped[str] = mapped_column(String(128), nullable=False, default="primary")
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    posting_method: Mapped[str] = mapped_column(String(24), nullable=False)
    posted_by_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid)
    automation_policy_version: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AccountingOutboxEventModel(Base):
    __tablename__ = "accounting_outbox_events"
    __table_args__ = (
        Index("ix_accounting_outbox_pending", "created_at", "id"),
        ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    aggregate_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
