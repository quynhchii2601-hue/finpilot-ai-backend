from datetime import datetime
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
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TransactionModel(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_transactions_positive_amount"),
        CheckConstraint("kind IN ('income', 'expense')", name="ck_transactions_kind"),
        CheckConstraint("length(currency) = 3", name="ck_transactions_currency_length"),
        Index("ix_transactions_created_at_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    kind: Mapped[str] = mapped_column(String(7), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email_normalized", name="uq_users_email_normalized"),
        CheckConstraint(
            "mfa_enabled = false OR mfa_secret_encrypted IS NOT NULL",
            name="ck_users_mfa_secret_when_enabled",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mfa_secret_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_last_used_step: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SessionModel(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_user_expires", "user_id", "expires_at"),
        Index("ix_sessions_refresh_family_id", "refresh_family_id"),
        UniqueConstraint("replaced_by_id", name="uq_sessions_replaced_by_id"),
        UniqueConstraint("id", "user_id", name="uq_sessions_id_user"),
        CheckConstraint("length(token_hash) = 32", name="ck_sessions_token_hash_length"),
        ForeignKeyConstraint(
            ["replaced_by_id", "user_id"],
            ["sessions.id", "sessions.user_id"],
            name="fk_sessions_replacement_same_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    refresh_family_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[UUID | None] = mapped_column(Uuid)
    mfa_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OneTimeTokenModel(Base):
    __tablename__ = "one_time_tokens"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')", name="ck_token_purpose"
        ),
        CheckConstraint("length(token_hash) = 32", name="ck_one_time_token_hash_length"),
        Index("ix_one_time_tokens_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(24), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EmailOutboxModel(Base):
    __tablename__ = "email_outbox"
    __table_args__ = (
        Index("ix_email_outbox_created_sent", "created_at", "sent_at"),
        Index(
            "ix_email_outbox_delivery_ready",
            "sent_at",
            "dead_lettered_at",
            "available_at",
            "locked_at",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    template: Mapped[str] = mapped_column(String(48), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(320), nullable=False)
    payload_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dead_lettered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(64))
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_message_id: Mapped[str | None] = mapped_column(String(128))


class AuthRateLimitModel(Base):
    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        CheckConstraint("length(key_hash) = 32", name="ck_auth_rate_limit_hash_length"),
        CheckConstraint("failure_count >= 0", name="ck_auth_rate_limit_failure_count"),
        Index("ix_auth_rate_limits_window_started", "window_started_at"),
    )

    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False)
    in_flight_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BusinessModel(Base):
    __tablename__ = "businesses"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(300))
    tax_id: Mapped[str | None] = mapped_column(String(64))
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UserBusinessAccessModel(Base):
    __tablename__ = "user_business_access"
    __table_args__ = (
        UniqueConstraint("user_id", "business_id", name="uq_user_business_access"),
        Index("ix_business_access_business_user", "business_id", "user_id"),
        CheckConstraint(
            "role IN ('business_owner', 'chief_accountant', 'accounting_staff')",
            name="ck_user_business_access_role",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BusinessInvitationModel(Base):
    __tablename__ = "business_invitations"
    __table_args__ = (
        CheckConstraint(
            "role IN ('business_owner', 'chief_accountant', 'accounting_staff')",
            name="ck_business_invitations_role",
        ),
        CheckConstraint("length(token_hash) = 32", name="ck_business_invitation_token_hash_length"),
        CheckConstraint("expires_at > created_at", name="ck_business_invitation_expiry"),
        CheckConstraint(
            "accepted_at IS NULL OR accepted_by_user_id IS NOT NULL",
            name="ck_business_invitation_acceptor",
        ),
        Index("ix_business_invitations_email_expiry", "email_normalized", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    invited_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    accepted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OnboardingProgressModel(Base):
    __tablename__ = "onboarding_progress"

    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True
    )
    current_step: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    draft_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AccountingConfigurationModel(Base):
    __tablename__ = "accounting_configurations"
    __table_args__ = (
        UniqueConstraint("business_id", "version", name="uq_accounting_config_business_version"),
        UniqueConstraint("id", "business_id", name="uq_accounting_config_id_business"),
        UniqueConstraint(
            "id",
            "business_id",
            "chart_of_accounts_version_id",
            name="uq_accounting_config_business_chart",
        ),
        CheckConstraint("version > 0", name="ck_accounting_config_positive_version"),
        CheckConstraint(
            "approval_status IN ('PENDING_BUSINESS_APPROVAL', 'APPROVED', 'REJECTED')",
            name="ck_accounting_config_approval_status",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')", name="ck_accounting_config_status"
        ),
        CheckConstraint("length(base_currency) = 3", name="ck_accounting_config_currency"),
        CheckConstraint(
            "currency_scale BETWEEN 0 AND 6", name="ck_accounting_config_currency_scale"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="DRAFT")
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_BUSINESS_APPROVAL"
    )
    jurisdiction: Mapped[str] = mapped_column(String(2), nullable=False, default="VN")
    regime_code: Mapped[str | None] = mapped_column(String(64))
    chart_of_accounts_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounting_catalog_versions.id")
    )
    report_template_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounting_catalog_versions.id")
    )
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False, default="VND")
    currency_scale: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rounding_rule_code: Mapped[str | None] = mapped_column(String(64))
    rounding_approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_BUSINESS_APPROVAL"
    )
    fiscal_year_start_month: Mapped[int | None] = mapped_column(Integer)
    fiscal_year_start_day: Mapped[int | None] = mapped_column(Integer)
    effective_from: Mapped[datetime | None] = mapped_column(Date)
    approved_by_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AccountingCatalogVersionModel(Base):
    __tablename__ = "accounting_catalog_versions"
    __table_args__ = (
        UniqueConstraint(
            "catalog_type",
            "jurisdiction",
            "regime_code",
            "version",
            name="uq_accounting_catalog_version",
        ),
        CheckConstraint(
            "catalog_type IN ('CHART_OF_ACCOUNTS', 'REPORT_TEMPLATES')",
            name="ck_accounting_catalog_type",
        ),
        CheckConstraint(
            "approval_status IN ('PENDING_BUSINESS_APPROVAL', 'APPROVED', 'REJECTED')",
            name="ck_accounting_catalog_approval",
        ),
        CheckConstraint("version > 0", name="ck_accounting_catalog_positive_version"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    catalog_type: Mapped[str] = mapped_column(String(32), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(2), nullable=False, default="VN")
    regime_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_BUSINESS_APPROVAL"
    )
    schema_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FiscalPeriodModel(Base):
    __tablename__ = "fiscal_periods"
    __table_args__ = (
        UniqueConstraint("business_id", "code", name="uq_fiscal_period_business_code"),
        UniqueConstraint("id", "business_id", name="uq_fiscal_period_id_business"),
        UniqueConstraint(
            "id", "business_id", "configuration_id", name="uq_fiscal_period_business_config"
        ),
        CheckConstraint("status IN ('OPEN', 'LOCKED', 'CLOSED')", name="ck_fiscal_period_status"),
        CheckConstraint("end_date >= start_date", name="ck_fiscal_period_date_range"),
        Index("ix_fiscal_period_business_status", "business_id", "status"),
        ForeignKeyConstraint(
            ["configuration_id", "business_id"],
            ["accounting_configurations.id", "accounting_configurations.business_id"],
            name="fk_fiscal_period_config_same_business",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    configuration_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    end_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="OPEN")
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OpeningBalanceBatchModel(Base):
    __tablename__ = "opening_balance_batches"
    __table_args__ = (
        UniqueConstraint("business_id", "scope_key", name="uq_opening_batch_business_scope"),
        UniqueConstraint("id", "business_id", name="uq_opening_batch_id_business"),
        CheckConstraint("version > 0", name="ck_opening_batch_positive_version"),
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_VALIDATION', 'VALIDATED', "
            "'ZERO_PENDING_POSTING', 'POSTED')",
            name="ck_opening_batch_status",
        ),
        CheckConstraint("debit_total >= 0 AND credit_total >= 0", name="ck_opening_batch_totals"),
        CheckConstraint("length(currency) = 3", name="ck_opening_batch_currency"),
        Index("ix_opening_batches_business_status", "business_id", "status"),
        ForeignKeyConstraint(
            ["configuration_id", "business_id"],
            ["accounting_configurations.id", "accounting_configurations.business_id"],
            name="fk_opening_batch_config_same_business",
        ),
        ForeignKeyConstraint(
            ["fiscal_period_id", "business_id"],
            ["fiscal_periods.id", "fiscal_periods.business_id"],
            name="fk_opening_batch_period_same_business",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    configuration_id: Mapped[UUID | None] = mapped_column(Uuid)
    fiscal_period_id: Mapped[UUID | None] = mapped_column(Uuid)
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    source_filename: Mapped[str | None] = mapped_column(String(255))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="VND")
    debit_total: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    credit_total: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    zero_balance_confirmed_by_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    zero_balance_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OpeningBalanceLineModel(Base):
    __tablename__ = "opening_balance_lines"
    __table_args__ = (
        CheckConstraint("debit >= 0 AND credit >= 0", name="ck_opening_line_nonnegative"),
        CheckConstraint("debit = 0 OR credit = 0", name="ck_opening_line_one_side"),
        CheckConstraint("length(currency) = 3", name="ck_opening_line_currency"),
        CheckConstraint("line_number > 0", name="ck_opening_line_number_positive"),
        Index("ix_opening_balance_lines_batch", "batch_id", "line_number"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    batch_id: Mapped[UUID] = mapped_column(
        ForeignKey("opening_balance_batches.id", ondelete="CASCADE"), nullable=False
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    account_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    debit: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    credit: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="VND")
    raw_row_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class AutomationSettingsModel(Base):
    __tablename__ = "automation_settings"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')", name="ck_automation_settings_mode"
        ),
        CheckConstraint(
            "auto_post_enabled = false OR mode = 'FULL_AUTO'",
            name="ck_automation_settings_enabled_mode",
        ),
    )

    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True
    )
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="HUMAN_IN_THE_LOOP")
    auto_post_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consented_by_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AutomationModeHistoryModel(Base):
    __tablename__ = "automation_mode_history"
    __table_args__ = (
        CheckConstraint(
            "previous_mode IS NULL OR previous_mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')",
            name="ck_automation_history_previous_mode",
        ),
        CheckConstraint(
            "new_mode IN ('HUMAN_IN_THE_LOOP', 'FULL_AUTO')",
            name="ck_automation_history_new_mode",
        ),
        Index("ix_automation_mode_history_business_changed", "business_id", "changed_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    previous_mode: Mapped[str | None] = mapped_column(String(24))
    new_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    consent_version: Mapped[str | None] = mapped_column(String(64))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MFARecoveryCodeModel(Base):
    __tablename__ = "mfa_recovery_codes"
    __table_args__ = (
        CheckConstraint("length(code_hash) = 32", name="ck_mfa_recovery_code_hash_length"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    code_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SecurityAuditEventModel(Base):
    __tablename__ = "security_audit_events"
    __table_args__ = (Index("ix_security_audit_events_user_created", "user_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    # Audit identifiers intentionally have no FK: account deletion must not rewrite history.
    user_id: Mapped[UUID | None] = mapped_column(Uuid)
    business_id: Mapped[UUID | None] = mapped_column(Uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# Import at the end so accounting models register on shared metadata without a circular import.
from finpilot_ai_backend.infrastructure.database import accounting_models as accounting_models  # noqa: E402, F401
from finpilot_ai_backend.infrastructure.database import document_models as document_models  # noqa: E402, F401
