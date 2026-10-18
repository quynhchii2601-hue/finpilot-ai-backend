"""Real PostgreSQL concurrency and database-guard tests for P04 posting."""

import asyncio
import os
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.accounting.engine import post_manual
from finpilot_ai_backend.infrastructure.database.accounting_models import (
    AccountingAccountModel,
    AccountingPostingRecordModel,
    JournalEntryLineModel,
    JournalEntryModel,
)
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingCatalogVersionModel,
    AccountingConfigurationModel,
    BusinessModel,
    FiscalPeriodModel,
    OpeningBalanceBatchModel,
    OpeningBalanceLineModel,
    UserBusinessAccessModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.opening_balances import (
    OpeningConfirmationRequest,
    confirm_and_post_opening_balance,
)


def _url():
    value = os.getenv("TEST_POSTGRES_URL")
    if value:
        return value
    if os.getenv("CI"):
        pytest.fail("CI requires TEST_POSTGRES_URL; P04 PostgreSQL tests may not be skipped.")
    pytest.skip("Set TEST_POSTGRES_URL to a migrated PostgreSQL database.")


@pytest_asyncio.fixture
async def pg_accounting():
    engine = create_async_engine(_url(), pool_size=8, max_overflow=4)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.connect() as connection:
        version = await connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert version == "0009_accounting_engine"
        pg_version = await connection.scalar(text("SHOW server_version"))
    now = datetime.now(UTC)
    business_id, user_id = uuid4(), uuid4()
    chart_id, report_id, config_id, period_id = uuid4(), uuid4(), uuid4(), uuid4()
    debit_account_id, credit_account_id = uuid4(), uuid4()
    entry_id = uuid4()
    test_regime = f"TEST_{uuid4().hex}"
    async with sessions() as session, session.begin():
        session.add(
            BusinessModel(
                id=business_id,
                name="P04 isolated test",
                timezone="UTC",
                currency="VND",
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            UserModel(
                id=user_id,
                email=f"{user_id}@example.test",
                email_normalized=f"{user_id}@example.test",
                password_hash="test-hash",
                mfa_enabled=False,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        session.add(
            UserBusinessAccessModel(
                id=uuid4(),
                user_id=user_id,
                business_id=business_id,
                role="chief_accountant",
                created_at=now,
            )
        )
        await session.flush()
        session.add_all(
            [
                AccountingCatalogVersionModel(
                    id=chart_id,
                    catalog_type="CHART_OF_ACCOUNTS",
                    jurisdiction="VN",
                    regime_code=test_regime,
                    version=1,
                    approval_status="APPROVED",
                    schema_json="{}",
                    created_at=now,
                ),
                AccountingCatalogVersionModel(
                    id=report_id,
                    catalog_type="REPORT_TEMPLATES",
                    jurisdiction="VN",
                    regime_code=test_regime,
                    version=1,
                    approval_status="APPROVED",
                    schema_json="{}",
                    created_at=now,
                ),
            ]
        )
        await session.flush()
        session.add(
            AccountingConfigurationModel(
                id=config_id,
                business_id=business_id,
                version=1,
                status="ACTIVE",
                approval_status="APPROVED",
                jurisdiction="VN",
                regime_code=test_regime,
                chart_of_accounts_version_id=chart_id,
                report_template_version_id=report_id,
                base_currency="VND",
                currency_scale=2,
                rounding_rule_code="TEST_ONLY",
                rounding_approval_status="APPROVED",
                fiscal_year_start_month=1,
                fiscal_year_start_day=1,
                effective_from=date(2026, 1, 1),
                approved_by_user_id=user_id,
                approved_at=now,
                created_at=now,
            )
        )
        await session.flush()
        session.add(
            FiscalPeriodModel(
                id=period_id,
                business_id=business_id,
                configuration_id=config_id,
                code="TEST-2026",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                status="OPEN",
                locked_at=None,
                created_at=now,
            )
        )
        session.add_all(
            [
                AccountingAccountModel(
                    id=debit_account_id,
                    catalog_version_id=chart_id,
                    code="TEST-DEBIT",
                    name="Test debit",
                    is_active=True,
                    attributes_json="{}",
                    created_at=now,
                ),
                AccountingAccountModel(
                    id=credit_account_id,
                    catalog_version_id=chart_id,
                    code="TEST-CREDIT",
                    name="Test credit",
                    is_active=True,
                    attributes_json="{}",
                    created_at=now,
                ),
            ]
        )
        await session.flush()
        session.add(
            JournalEntryModel(
                id=entry_id,
                business_id=business_id,
                configuration_id=config_id,
                chart_version_id=chart_id,
                fiscal_period_id=period_id,
                accounting_date=date(2026, 10, 1),
                memo="PostgreSQL concurrency acceptance",
                status="APPROVED",
                posting_method=None,
                source_type=None,
                source_id=None,
                operation_kind=None,
                allocation_key=None,
                reverses_entry_id=None,
                version=1,
                created_by_user_id=user_id,
                approved_by_user_id=user_id,
                approved_at=now,
                approval_reference="test approval",
                posted_by_user_id=None,
                posted_by_type=None,
                posted_at=None,
                automation_policy_version=None,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        session.add_all(
            [
                JournalEntryLineModel(
                    id=uuid4(),
                    journal_entry_id=entry_id,
                    business_id=business_id,
                    chart_version_id=chart_id,
                    account_id=debit_account_id,
                    line_number=1,
                    description="debit",
                    debit=Decimal("123.4500"),
                    credit=Decimal("0"),
                    currency="VND",
                ),
                JournalEntryLineModel(
                    id=uuid4(),
                    journal_entry_id=entry_id,
                    business_id=business_id,
                    chart_version_id=chart_id,
                    account_id=credit_account_id,
                    line_number=2,
                    description="credit",
                    debit=Decimal("0"),
                    credit=Decimal("123.4500"),
                    currency="VND",
                ),
            ]
        )
    yield sessions, business_id, user_id, entry_id, pg_version
    await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_concurrent_duplicate_posting_has_one_record_and_is_idempotent(
    pg_accounting,
):
    sessions, business_id, actor_id, entry_id, version = pg_accounting
    start = asyncio.Event()

    async def attempt():
        async with sessions() as session:
            entry = await session.get(JournalEntryModel, entry_id)
            await start.wait()
            result, replay = await post_manual(
                session, entry, actor_id, "p04-concurrency", "same-idempotency-key"
            )
            await session.commit()
            return result.status, replay

    first = asyncio.create_task(attempt())
    second = asyncio.create_task(attempt())
    start.set()
    results = await asyncio.gather(first, second)
    assert sorted(replay for _, replay in results) == [False, True]
    assert all(status == "POSTED" for status, _ in results)
    async with sessions() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(AccountingPostingRecordModel)
            .where(AccountingPostingRecordModel.business_id == business_id)
        )
        entry = await session.get(JournalEntryModel, entry_id)
        assert count == 1
        assert version.startswith("17.")
        assert entry.posting_method == "MANUAL_APPROVAL"
        with pytest.raises(DBAPIError):
            await session.execute(
                text("UPDATE journal_entries SET memo='mutated' WHERE id=:id"), {"id": entry_id}
            )


@pytest.mark.asyncio
async def test_postgres_locked_period_rejects_posting(pg_accounting):
    sessions, business_id, actor_id, entry_id, _ = pg_accounting
    async with sessions() as session, session.begin():
        entry = await session.get(JournalEntryModel, entry_id)
        period = await session.get(FiscalPeriodModel, entry.fiscal_period_id)
        period.status = "LOCKED"
    async with sessions() as session:
        entry = await session.get(JournalEntryModel, entry_id)
        with pytest.raises(HTTPException) as error:
            await post_manual(session, entry, actor_id, "locked-period-test", "locked-period-key")
        assert error.value.status_code == 409
        await session.rollback()
    async with sessions() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(AccountingPostingRecordModel)
            .where(AccountingPostingRecordModel.business_id == business_id)
        )
        assert count == 0


@pytest.mark.asyncio
async def test_postgres_direct_draft_to_posted_transition_requires_approval(pg_accounting):
    sessions, _, _, entry_id, _ = pg_accounting
    async with sessions() as session:
        await session.execute(
            text("UPDATE journal_entries SET status='DRAFT' WHERE id=:id"), {"id": entry_id}
        )
        await session.commit()
    async with sessions() as session:
        with pytest.raises(DBAPIError):
            await session.execute(
                text("UPDATE journal_entries SET status='POSTED' WHERE id=:id"),
                {"id": entry_id},
            )
        await session.rollback()


@pytest.mark.asyncio
async def test_postgres_reversal_is_a_new_posted_entry(pg_accounting):
    sessions, business_id, actor_id, entry_id, _ = pg_accounting
    async with sessions() as session:
        original = await session.get(JournalEntryModel, entry_id)
        await post_manual(session, original, actor_id, "reversal-setup", "original-post-key")
        await session.commit()

    reversal_id = uuid4()
    now = datetime.now(UTC)
    async with sessions() as session:
        original = await session.get(JournalEntryModel, entry_id)
        original_lines = list(
            await session.scalars(
                select(JournalEntryLineModel)
                .where(JournalEntryLineModel.journal_entry_id == entry_id)
                .order_by(JournalEntryLineModel.line_number)
            )
        )
        reversal = JournalEntryModel(
            id=reversal_id,
            business_id=business_id,
            configuration_id=original.configuration_id,
            chart_version_id=original.chart_version_id,
            fiscal_period_id=original.fiscal_period_id,
            accounting_date=original.accounting_date,
            memo="Test reversal",
            status="APPROVED",
            posting_method="MANUAL_APPROVAL",
            source_type="REVERSAL",
            source_id=str(reversal_id),
            operation_kind="JOURNAL_POST",
            allocation_key="primary",
            reverses_entry_id=original.id,
            version=1,
            created_by_user_id=actor_id,
            approved_by_user_id=actor_id,
            approved_at=now,
            approval_reference="acceptance reversal",
            posted_by_user_id=None,
            posted_by_type=None,
            posted_at=None,
            automation_policy_version=None,
            created_at=now,
            updated_at=now,
        )
        session.add(reversal)
        await session.flush()
        session.add_all(
            JournalEntryLineModel(
                id=uuid4(),
                journal_entry_id=reversal.id,
                business_id=business_id,
                chart_version_id=original.chart_version_id,
                account_id=line.account_id,
                line_number=index,
                description=line.description,
                debit=line.credit,
                credit=line.debit,
                currency=line.currency,
            )
            for index, line in enumerate(original_lines, 1)
        )
        await session.flush()
        await post_manual(session, reversal, actor_id, "reversal-acceptance", "reversal-post-key")
        await session.commit()

    async with sessions() as session:
        original = await session.get(JournalEntryModel, entry_id)
        reversal = await session.get(JournalEntryModel, reversal_id)
        original_lines_after = list(
            await session.scalars(
                select(JournalEntryLineModel)
                .where(JournalEntryLineModel.journal_entry_id == entry_id)
                .order_by(JournalEntryLineModel.line_number)
            )
        )
        assert original.status == "POSTED"
        assert reversal.status == "POSTED"
        assert reversal.reverses_entry_id == original.id
        assert [(x.debit, x.credit) for x in original_lines_after] == [
            (Decimal("123.4500"), Decimal("0.0000")),
            (Decimal("0.0000"), Decimal("123.4500")),
        ]


@pytest.mark.asyncio
async def test_postgres_opening_confirmation_posts_once_and_zero_creates_no_journal(
    pg_accounting,
):
    sessions, business_id, actor_id, _, _ = pg_accounting
    now = datetime.now(UTC)
    batch_id, zero_batch_id = uuid4(), uuid4()
    async with sessions() as session:
        config = await session.scalar(
            select(AccountingConfigurationModel).where(
                AccountingConfigurationModel.business_id == business_id
            )
        )
        period = await session.scalar(
            select(FiscalPeriodModel).where(FiscalPeriodModel.business_id == business_id)
        )
        session.add(
            OpeningBalanceBatchModel(
                id=batch_id,
                business_id=business_id,
                configuration_id=config.id,
                fiscal_period_id=period.id,
                scope_key=f"opening-{batch_id.hex}",
                version=1,
                status="DRAFT",
                source_filename="balances.csv",
                currency="VND",
                debit_total=Decimal("123.4500"),
                credit_total=Decimal("123.4500"),
                zero_balance_confirmed_by_user_id=None,
                zero_balance_confirmed_at=None,
                posted_at=None,
                created_at=now,
                updated_at=now,
            )
        )
        session.add_all(
            [
                OpeningBalanceLineModel(
                    id=uuid4(),
                    batch_id=batch_id,
                    line_number=1,
                    account_code="TEST-DEBIT",
                    description="cash",
                    debit=Decimal("123.4500"),
                    credit=Decimal("0"),
                    currency="VND",
                    raw_row_json="{}",
                ),
                OpeningBalanceLineModel(
                    id=uuid4(),
                    batch_id=batch_id,
                    line_number=2,
                    account_code="TEST-CREDIT",
                    description="equity",
                    debit=Decimal("0"),
                    credit=Decimal("123.4500"),
                    currency="VND",
                    raw_row_json="{}",
                ),
            ]
        )
        session.add(
            OpeningBalanceBatchModel(
                id=zero_batch_id,
                business_id=business_id,
                configuration_id=config.id,
                fiscal_period_id=period.id,
                scope_key=f"zero-{zero_batch_id.hex}",
                version=1,
                status="ZERO_PENDING_POSTING",
                source_filename=None,
                currency="VND",
                debit_total=Decimal("0"),
                credit_total=Decimal("0"),
                zero_balance_confirmed_by_user_id=actor_id,
                zero_balance_confirmed_at=now,
                posted_at=None,
                created_at=now,
                updated_at=now,
            )
        )
        await session.commit()

    request = SimpleNamespace(state=SimpleNamespace(request_id="p04-opening-integration"))
    context = SimpleNamespace(business=SimpleNamespace(id=business_id))
    async with sessions() as session:
        result = await confirm_and_post_opening_balance(
            batch_id,
            OpeningConfirmationRequest(expected_version=1, accounting_date=date(2026, 10, 1)),
            request,
            "opening-idempotency-key",
            context,
            SimpleNamespace(id=actor_id),
            session,
        )
    assert result["status"] == "POSTED"
    assert result["zero_balance"] is False
    async with sessions() as session:
        replay = await confirm_and_post_opening_balance(
            batch_id,
            OpeningConfirmationRequest(expected_version=1, accounting_date=date(2026, 10, 1)),
            request,
            "opening-idempotency-key",
            context,
            SimpleNamespace(id=actor_id),
            session,
        )
    assert replay["idempotent_replay"] is True
    async with sessions() as session:
        zero_result = await confirm_and_post_opening_balance(
            zero_batch_id,
            OpeningConfirmationRequest(expected_version=1, accounting_date=date(2026, 10, 1)),
            request,
            "zero-opening-key",
            context,
            SimpleNamespace(id=actor_id),
            session,
        )
        count = await session.scalar(
            select(func.count())
            .select_from(JournalEntryModel)
            .where(
                JournalEntryModel.source_type == "OPENING_BALANCE",
                JournalEntryModel.source_id == str(zero_batch_id),
            )
        )
    assert zero_result["zero_balance"] is True
    assert zero_result["journal_entry_id"] is None
    assert count == 0
