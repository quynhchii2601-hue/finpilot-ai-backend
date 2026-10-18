"""Add append-only double-entry accounting engine persistence."""

# SQL trigger definitions are deliberately kept as readable DDL statements.
# ruff: noqa: E501

import sqlalchemy as sa
from alembic import op

revision = "0009_accounting_engine"
down_revision = "0008_accounting_opening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        op.create_unique_constraint(
            "uq_accounting_config_business_chart",
            "accounting_configurations",
            ["id", "business_id", "chart_of_accounts_version_id"],
        )
        op.create_unique_constraint(
            "uq_fiscal_period_business_config",
            "fiscal_periods",
            ["id", "business_id", "configuration_id"],
        )
    else:
        with op.batch_alter_table("accounting_configurations", recreate="always") as batch:
            batch.create_unique_constraint(
                "uq_accounting_config_business_chart",
                ["id", "business_id", "chart_of_accounts_version_id"],
            )
        with op.batch_alter_table("fiscal_periods", recreate="always") as batch:
            batch.create_unique_constraint(
                "uq_fiscal_period_business_config", ["id", "business_id", "configuration_id"]
            )
    op.create_table(
        "accounting_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalog_version_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("attributes_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(code) BETWEEN 1 AND 64", name="ck_accounting_account_code"),
        sa.ForeignKeyConstraint(
            ["catalog_version_id"], ["accounting_catalog_versions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "catalog_version_id", "code", name="uq_accounting_account_catalog_code"
        ),
        sa.UniqueConstraint("id", "catalog_version_id", name="uq_account_id_catalog"),
    )
    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=False),
        sa.Column("chart_version_id", sa.Uuid(), nullable=False),
        sa.Column("fiscal_period_id", sa.Uuid(), nullable=False),
        sa.Column("accounting_date", sa.Date(), nullable=False),
        sa.Column("memo", sa.String(500), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("posting_method", sa.String(24)),
        sa.Column("source_type", sa.String(64)),
        sa.Column("source_id", sa.String(128)),
        sa.Column("operation_kind", sa.String(64)),
        sa.Column("allocation_key", sa.String(128)),
        sa.Column("reverses_entry_id", sa.Uuid()),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid()),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("approval_reference", sa.String(200)),
        sa.Column("posted_by_user_id", sa.Uuid()),
        sa.Column("posted_by_type", sa.String(16)),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("automation_policy_version", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version > 0", name="ck_journal_entry_version"),
        sa.CheckConstraint(
            "status IN ('DRAFT','REVIEW_REQUIRED','APPROVED','POSTED','REJECTED')",
            name="ck_journal_entry_status",
        ),
        sa.CheckConstraint(
            "posting_method IS NULL OR posting_method IN ('AUTO','MANUAL_APPROVAL')",
            name="ck_journal_entry_posting_method",
        ),
        sa.CheckConstraint(
            "source_type IS NULL OR length(source_type) BETWEEN 1 AND 64",
            name="ck_journal_entry_source_type",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["configuration_id", "business_id", "chart_version_id"],
            [
                "accounting_configurations.id",
                "accounting_configurations.business_id",
                "accounting_configurations.chart_of_accounts_version_id",
            ],
            name="fk_journal_entry_config_business_chart",
        ),
        sa.ForeignKeyConstraint(
            ["fiscal_period_id", "business_id", "configuration_id"],
            ["fiscal_periods.id", "fiscal_periods.business_id", "fiscal_periods.configuration_id"],
            name="fk_journal_entry_period_business_config",
        ),
        sa.ForeignKeyConstraint(
            ["reverses_entry_id", "business_id"],
            ["journal_entries.id", "journal_entries.business_id"],
            name="fk_journal_entry_reverses_same_business",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["posted_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_journal_entry_id_business"),
        sa.UniqueConstraint(
            "id", "business_id", "chart_version_id", name="uq_journal_entry_business_chart"
        ),
        sa.UniqueConstraint(
            "business_id", "reverses_entry_id", name="uq_journal_entry_single_reversal"
        ),
    )
    op.create_index(
        "ix_journal_entry_business_period_date",
        "journal_entries",
        ["business_id", "fiscal_period_id", "accounting_date", "id"],
    )
    op.create_index(
        "ix_journal_entry_business_status", "journal_entries", ["business_id", "status"]
    )
    op.create_table(
        "journal_entry_lines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("journal_entry_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("chart_version_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(500)),
        sa.Column("debit", sa.Numeric(20, 4), nullable=False),
        sa.Column("credit", sa.Numeric(20, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.CheckConstraint("line_number > 0", name="ck_journal_line_number"),
        sa.CheckConstraint("debit >= 0 AND credit >= 0", name="ck_journal_line_nonnegative"),
        sa.CheckConstraint(
            "(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)",
            name="ck_journal_line_one_side",
        ),
        sa.CheckConstraint("length(currency) = 3", name="ck_journal_line_currency"),
        sa.ForeignKeyConstraint(
            ["journal_entry_id", "business_id", "chart_version_id"],
            [
                "journal_entries.id",
                "journal_entries.business_id",
                "journal_entries.chart_version_id",
            ],
            name="fk_journal_line_entry_business_chart",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["account_id", "chart_version_id"],
            ["accounting_accounts.id", "accounting_accounts.catalog_version_id"],
            name="fk_journal_line_account_chart",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("journal_entry_id", "line_number", name="uq_journal_line_number"),
    )
    op.create_index(
        "ix_journal_lines_entry_account", "journal_entry_lines", ["journal_entry_id", "account_id"]
    )
    op.create_table(
        "accounting_posting_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("journal_entry_id", sa.Uuid()),
        sa.Column("opening_balance_batch_id", sa.Uuid()),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_id", sa.String(128), nullable=False),
        sa.Column("operation_kind", sa.String(64), nullable=False),
        sa.Column("allocation_key", sa.String(128), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("payload_digest", sa.String(64), nullable=False),
        sa.Column("posting_method", sa.String(24), nullable=False),
        sa.Column("posted_by_type", sa.String(16), nullable=False),
        sa.Column("actor_user_id", sa.Uuid()),
        sa.Column("automation_policy_version", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "posting_method IN ('AUTO','MANUAL_APPROVAL')", name="ck_posting_record_method"
        ),
        sa.CheckConstraint(
            "posted_by_type IN ('SYSTEM','USER')", name="ck_posting_record_actor_type"
        ),
        sa.CheckConstraint(
            "(journal_entry_id IS NOT NULL OR opening_balance_batch_id IS NOT NULL) "
            "AND (opening_balance_batch_id IS NULL OR source_type = 'OPENING_BALANCE')",
            name="ck_posting_record_single_target",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["journal_entry_id", "business_id"],
            ["journal_entries.id", "journal_entries.business_id"],
            name="fk_posting_journal_same_business",
        ),
        sa.ForeignKeyConstraint(
            ["opening_balance_batch_id", "business_id"],
            ["opening_balance_batches.id", "opening_balance_batches.business_id"],
            name="fk_posting_opening_same_business",
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("journal_entry_id", name="uq_posting_record_journal"),
        sa.UniqueConstraint("opening_balance_batch_id", name="uq_posting_record_opening_batch"),
        sa.UniqueConstraint(
            "business_id", "operation_kind", "idempotency_key", name="uq_posting_idempotency_key"
        ),
        sa.UniqueConstraint(
            "business_id",
            "source_type",
            "source_id",
            "operation_kind",
            "allocation_key",
            name="uq_posting_semantic_source",
        ),
    )
    op.create_table(
        "accounting_outbox_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_accounting_outbox_pending", "accounting_outbox_events", ["created_at", "id"]
    )

    if op.get_bind().dialect.name == "sqlite":
        op.execute(
            "CREATE TRIGGER journal_lines_insert_draft BEFORE INSERT ON journal_entry_lines WHEN (SELECT status FROM journal_entries WHERE id = NEW.journal_entry_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted journal lines are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_lines_update_draft BEFORE UPDATE ON journal_entry_lines WHEN (SELECT status FROM journal_entries WHERE id = OLD.journal_entry_id) = 'POSTED' OR (SELECT status FROM journal_entries WHERE id = NEW.journal_entry_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted journal lines are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_lines_delete_draft BEFORE DELETE ON journal_entry_lines WHEN (SELECT status FROM journal_entries WHERE id = OLD.journal_entry_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted journal lines are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posted_immutable BEFORE UPDATE ON journal_entries WHEN OLD.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted journal entries are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posting_guard BEFORE INSERT ON journal_entries WHEN NEW.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'journal must be posted through the accounting engine'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_approval_guard BEFORE UPDATE OF status ON journal_entries WHEN NEW.status = 'POSTED' AND OLD.status <> 'APPROVED' BEGIN SELECT RAISE(ABORT, 'only an approved journal may be posted'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posted_balance BEFORE UPDATE OF status ON journal_entries WHEN NEW.status = 'POSTED' AND OLD.status <> 'POSTED' AND ((SELECT count(*) FROM journal_entry_lines WHERE journal_entry_id = NEW.id) < 2 OR (SELECT coalesce(sum(debit),0) FROM journal_entry_lines WHERE journal_entry_id = NEW.id) <= 0 OR (SELECT coalesce(sum(debit),0) FROM journal_entry_lines WHERE journal_entry_id = NEW.id) <> (SELECT coalesce(sum(credit),0) FROM journal_entry_lines WHERE journal_entry_id = NEW.id)) BEGIN SELECT RAISE(ABORT, 'posted journal must have at least two balanced lines'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posting_evidence BEFORE UPDATE OF status ON journal_entries WHEN NEW.status = 'POSTED' AND OLD.status <> 'POSTED' AND ((SELECT count(*) FROM accounting_posting_records WHERE journal_entry_id = NEW.id) <> 1 OR NOT EXISTS (SELECT 1 FROM security_audit_events WHERE business_id = NEW.business_id AND event_type IN ('journal.posted','opening_balance.posted') AND metadata_json LIKE '%' || NEW.id || '%') OR NOT EXISTS (SELECT 1 FROM accounting_outbox_events WHERE business_id = NEW.business_id AND aggregate_id = NEW.id AND event_type IN ('journal.posted','opening_balance.posted')) OR EXISTS (SELECT 1 FROM journal_entry_lines l JOIN accounting_configurations c ON c.id = NEW.configuration_id WHERE l.journal_entry_id = NEW.id AND l.currency <> c.base_currency)) BEGIN SELECT RAISE(ABORT, 'posted journal is missing valid currency, receipt, audit, or outbox evidence'); END"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posted_no_delete BEFORE DELETE ON journal_entries WHEN OLD.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted journal entries are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER posting_record_no_update BEFORE UPDATE ON accounting_posting_records BEGIN SELECT RAISE(ABORT, 'posting records are append-only'); END"
        )
        op.execute(
            "CREATE TRIGGER posting_record_no_delete BEFORE DELETE ON accounting_posting_records BEGIN SELECT RAISE(ABORT, 'posting records are append-only'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_batch_posted_immutable BEFORE UPDATE ON opening_balance_batches WHEN OLD.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted opening batches are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_batch_posting_guard BEFORE INSERT ON opening_balance_batches WHEN NEW.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'opening batch must be posted through the accounting engine'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_batch_posting_evidence BEFORE UPDATE OF status ON opening_balance_batches WHEN NEW.status = 'POSTED' AND OLD.status <> 'POSTED' AND ((SELECT count(*) FROM accounting_posting_records WHERE opening_balance_batch_id = NEW.id) <> 1 OR NOT EXISTS (SELECT 1 FROM security_audit_events WHERE business_id = NEW.business_id AND event_type = 'opening_balance.posted' AND metadata_json LIKE '%' || NEW.id || '%') OR NOT EXISTS (SELECT 1 FROM accounting_outbox_events e WHERE e.business_id = NEW.business_id AND e.event_type = 'opening_balance.posted' AND (e.aggregate_id = NEW.id OR e.aggregate_id IN (SELECT journal_entry_id FROM accounting_posting_records WHERE opening_balance_batch_id = NEW.id AND journal_entry_id IS NOT NULL)))) BEGIN SELECT RAISE(ABORT, 'posted opening batch is missing receipt, audit, or outbox evidence'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_batch_posted_no_delete BEFORE DELETE ON opening_balance_batches WHEN OLD.status = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted opening batches are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_lines_posted_immutable BEFORE INSERT ON opening_balance_lines WHEN (SELECT status FROM opening_balance_batches WHERE id = NEW.batch_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted opening lines are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_lines_posted_update BEFORE UPDATE ON opening_balance_lines WHEN (SELECT status FROM opening_balance_batches WHERE id = OLD.batch_id) = 'POSTED' OR (SELECT status FROM opening_balance_batches WHERE id = NEW.batch_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted opening lines are immutable'); END"
        )
        op.execute(
            "CREATE TRIGGER opening_lines_posted_delete BEFORE DELETE ON opening_balance_lines WHEN (SELECT status FROM opening_balance_batches WHERE id = OLD.batch_id) = 'POSTED' BEGIN SELECT RAISE(ABORT, 'posted opening lines are immutable'); END"
        )
    elif op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE FUNCTION reject_posted_accounting_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN "
            "IF TG_TABLE_NAME = 'journal_entries' THEN "
            "IF TG_OP = 'INSERT' AND NEW.status = 'POSTED' THEN RAISE EXCEPTION 'journal must be posted through the accounting engine'; END IF; "
            "IF TG_OP = 'UPDATE' AND NEW.status = 'POSTED' AND OLD.status <> 'APPROVED' THEN RAISE EXCEPTION 'only an approved journal may be posted'; END IF; "
            "IF TG_OP <> 'INSERT' THEN IF OLD.status = 'POSTED' THEN "
            "RAISE EXCEPTION 'posted journal entries are immutable'; END IF; END IF; "
            "ELSIF TG_TABLE_NAME = 'journal_entry_lines' THEN "
            "IF TG_OP <> 'INSERT' THEN IF EXISTS (SELECT 1 FROM journal_entries WHERE id = OLD.journal_entry_id AND status = 'POSTED') THEN "
            "RAISE EXCEPTION 'posted journal lines are immutable'; END IF; END IF; "
            "IF TG_OP <> 'DELETE' THEN IF EXISTS (SELECT 1 FROM journal_entries WHERE id = NEW.journal_entry_id AND status = 'POSTED') THEN "
            "RAISE EXCEPTION 'posted journal lines are immutable'; END IF; END IF; "
            "ELSIF TG_TABLE_NAME = 'accounting_posting_records' THEN "
            "RAISE EXCEPTION 'posting records are append-only'; END IF; "
            "IF TG_OP = 'DELETE' THEN RETURN OLD; END IF; RETURN NEW; END; $$"
        )
        op.execute(
            "CREATE TRIGGER journal_header_posted_immutable BEFORE UPDATE OR DELETE ON journal_entries FOR EACH ROW EXECUTE FUNCTION reject_posted_accounting_mutation()"
        )
        op.execute(
            "CREATE TRIGGER journal_lines_posted_immutable BEFORE UPDATE OR DELETE ON journal_entry_lines FOR EACH ROW EXECUTE FUNCTION reject_posted_accounting_mutation()"
        )
        op.execute(
            "CREATE TRIGGER journal_lines_posted_no_insert BEFORE INSERT ON journal_entry_lines FOR EACH ROW EXECUTE FUNCTION reject_posted_accounting_mutation()"
        )
        op.execute(
            "CREATE TRIGGER posting_record_append_only BEFORE UPDATE OR DELETE ON accounting_posting_records FOR EACH ROW EXECUTE FUNCTION reject_posted_accounting_mutation()"
        )
        op.execute(
            "CREATE FUNCTION reject_posted_opening_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN IF TG_TABLE_NAME = 'opening_balance_batches' THEN "
            "IF TG_OP = 'INSERT' AND NEW.status = 'POSTED' THEN RAISE EXCEPTION 'opening batch must be posted through the accounting engine'; END IF; "
            "IF TG_OP = 'UPDATE' AND NEW.status = 'POSTED' AND OLD.status NOT IN ('DRAFT','VALIDATED','ZERO_PENDING_POSTING') THEN RAISE EXCEPTION 'opening batch is not confirmable'; END IF; "
            "IF TG_OP <> 'INSERT' AND OLD.status = 'POSTED' THEN RAISE EXCEPTION 'posted opening batches are immutable'; END IF; "
            "ELSE IF TG_OP <> 'INSERT' THEN IF EXISTS (SELECT 1 FROM opening_balance_batches WHERE id = OLD.batch_id AND status = 'POSTED') THEN RAISE EXCEPTION 'posted opening lines are immutable'; END IF; END IF; "
            "IF TG_OP <> 'DELETE' THEN IF EXISTS (SELECT 1 FROM opening_balance_batches WHERE id = NEW.batch_id AND status = 'POSTED') THEN RAISE EXCEPTION 'posted opening lines are immutable'; END IF; END IF; END IF; "
            "IF TG_OP = 'DELETE' THEN RETURN OLD; END IF; RETURN NEW; END; $$"
        )
        op.execute(
            "CREATE TRIGGER opening_batch_posted_immutable BEFORE UPDATE OR DELETE ON opening_balance_batches FOR EACH ROW EXECUTE FUNCTION reject_posted_opening_mutation()"
        )
        op.execute(
            "CREATE TRIGGER opening_lines_posted_immutable BEFORE INSERT OR UPDATE OR DELETE ON opening_balance_lines FOR EACH ROW EXECUTE FUNCTION reject_posted_opening_mutation()"
        )
        op.execute(
            "CREATE FUNCTION enforce_posted_journal_balance() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "DECLARE line_count integer; debit_total numeric; credit_total numeric; v_base_currency text; "
            "BEGIN IF NEW.status = 'POSTED' AND (TG_OP = 'INSERT' OR OLD.status <> 'POSTED') THEN "
            "SELECT count(*), coalesce(sum(debit),0), coalesce(sum(credit),0) INTO line_count, debit_total, credit_total "
            "FROM journal_entry_lines WHERE journal_entry_id = NEW.id; "
            "IF line_count < 2 OR debit_total <= 0 OR debit_total <> credit_total THEN "
            "RAISE EXCEPTION 'posted journal must have at least two balanced lines'; END IF; "
            "SELECT accounting_configurations.base_currency INTO v_base_currency FROM accounting_configurations WHERE id = NEW.configuration_id; "
            "IF EXISTS (SELECT 1 FROM journal_entry_lines WHERE journal_entry_id = NEW.id AND currency <> v_base_currency) THEN RAISE EXCEPTION 'posted journal line currency does not match configuration'; END IF; "
            "IF NOT EXISTS (SELECT 1 FROM accounting_posting_records WHERE journal_entry_id = NEW.id) THEN RAISE EXCEPTION 'posted journal has no posting receipt'; END IF; "
            "IF NOT EXISTS (SELECT 1 FROM security_audit_events WHERE business_id = NEW.business_id AND event_type IN ('journal.posted','opening_balance.posted') AND metadata_json LIKE '%' || NEW.id::text || '%') THEN RAISE EXCEPTION 'posted journal has no audit event'; END IF; "
            "IF NOT EXISTS (SELECT 1 FROM accounting_outbox_events WHERE business_id = NEW.business_id AND aggregate_id = NEW.id AND event_type IN ('journal.posted','opening_balance.posted')) THEN RAISE EXCEPTION 'posted journal has no outbox event'; END IF; END IF; RETURN NEW; END; $$"
        )
        op.execute(
            "CREATE CONSTRAINT TRIGGER journal_posted_balance AFTER INSERT OR UPDATE ON journal_entries "
            "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION enforce_posted_journal_balance()"
        )
        op.execute(
            "CREATE FUNCTION enforce_posted_opening_receipt() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN IF NEW.status = 'POSTED' AND (TG_OP = 'INSERT' OR OLD.status <> 'POSTED') THEN "
            "IF NOT EXISTS (SELECT 1 FROM accounting_posting_records WHERE opening_balance_batch_id = NEW.id) THEN RAISE EXCEPTION 'posted opening batch has no posting receipt'; END IF; "
            "IF NOT EXISTS (SELECT 1 FROM security_audit_events WHERE business_id = NEW.business_id AND event_type = 'opening_balance.posted' AND metadata_json LIKE '%' || NEW.id::text || '%') THEN RAISE EXCEPTION 'posted opening batch has no audit event'; END IF; "
            "IF NOT EXISTS (SELECT 1 FROM accounting_outbox_events e WHERE e.business_id = NEW.business_id AND e.event_type = 'opening_balance.posted' AND (e.aggregate_id = NEW.id OR e.aggregate_id IN (SELECT journal_entry_id FROM accounting_posting_records WHERE opening_balance_batch_id = NEW.id AND journal_entry_id IS NOT NULL))) THEN RAISE EXCEPTION 'posted opening batch has no outbox event'; END IF; END IF; RETURN NEW; END; $$"
        )
        op.execute(
            "CREATE CONSTRAINT TRIGGER opening_posted_receipt AFTER INSERT OR UPDATE ON opening_balance_batches "
            "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION enforce_posted_opening_receipt()"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        for name in (
            "journal_lines_insert_draft",
            "journal_lines_update_draft",
            "journal_lines_delete_draft",
            "journal_header_posted_immutable",
            "journal_header_posting_guard",
            "journal_header_approval_guard",
            "journal_header_posted_balance",
            "journal_header_posting_evidence",
            "journal_header_posted_no_delete",
            "posting_record_no_update",
            "posting_record_no_delete",
            "opening_batch_posted_immutable",
            "opening_batch_posting_guard",
            "opening_batch_posting_evidence",
            "opening_batch_posted_no_delete",
            "opening_lines_posted_immutable",
            "opening_lines_posted_update",
            "opening_lines_posted_delete",
        ):
            op.execute(f"DROP TRIGGER IF EXISTS {name}")
    elif op.get_bind().dialect.name == "postgresql":
        for table, trigger in (
            ("journal_entries", "journal_header_posted_immutable"),
            ("journal_entry_lines", "journal_lines_posted_immutable"),
            ("journal_entry_lines", "journal_lines_posted_no_insert"),
            ("accounting_posting_records", "posting_record_append_only"),
            ("opening_balance_batches", "opening_batch_posted_immutable"),
            ("opening_balance_lines", "opening_lines_posted_immutable"),
        ):
            op.execute(f"DROP TRIGGER IF EXISTS {trigger} ON {table}")
        op.execute("DROP TRIGGER IF EXISTS opening_posted_receipt ON opening_balance_batches")
        op.execute("DROP FUNCTION IF EXISTS reject_posted_accounting_mutation()")
        op.execute("DROP FUNCTION IF EXISTS reject_posted_opening_mutation()")
        op.execute("DROP TRIGGER IF EXISTS journal_posted_balance ON journal_entries")
        op.execute("DROP FUNCTION IF EXISTS enforce_posted_journal_balance()")
        op.execute("DROP TRIGGER IF EXISTS opening_posted_receipt ON opening_balance_batches")
        op.execute("DROP FUNCTION IF EXISTS enforce_posted_opening_receipt()")
    op.drop_index("ix_accounting_outbox_pending", table_name="accounting_outbox_events")
    op.drop_table("accounting_outbox_events")
    op.drop_table("accounting_posting_records")
    op.drop_index("ix_journal_lines_entry_account", table_name="journal_entry_lines")
    op.drop_table("journal_entry_lines")
    op.drop_index("ix_journal_entry_business_status", table_name="journal_entries")
    op.drop_index("ix_journal_entry_business_period_date", table_name="journal_entries")
    op.drop_table("journal_entries")
    op.drop_table("accounting_accounts")
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint("uq_fiscal_period_business_config", "fiscal_periods", type_="unique")
        op.drop_constraint(
            "uq_accounting_config_business_chart", "accounting_configurations", type_="unique"
        )
    else:
        with op.batch_alter_table("fiscal_periods", recreate="always") as batch:
            batch.drop_constraint("uq_fiscal_period_business_config", type_="unique")
        with op.batch_alter_table("accounting_configurations", recreate="always") as batch:
            batch.drop_constraint("uq_accounting_config_business_chart", type_="unique")
