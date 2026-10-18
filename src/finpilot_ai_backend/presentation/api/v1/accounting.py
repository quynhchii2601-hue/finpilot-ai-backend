"""Tenant-scoped journal, posting, general-ledger, and period APIs."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, BeforeValidator, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application.accounting.engine import (
    LineValue,
    add_lines,
    audit,
    decimal_amount,
    lock_business,
    post_manual,
    require_locked_permission,
    require_postable_configuration,
    validate_accounts,
    validate_lines,
    validate_period,
)
from finpilot_ai_backend.domain.permissions import Permission
from finpilot_ai_backend.infrastructure.database.accounting_models import (
    AccountingAccountModel,
    JournalEntryLineModel,
    JournalEntryModel,
)
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingConfigurationModel,
    FiscalPeriodModel,
    OpeningBalanceBatchModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import (
    BusinessContext,
    business_context,
    require_business_permission,
)

router = APIRouter(tags=["accounting"])


def _decimal_text(value: object) -> str:
    if isinstance(value, (float, bool)) or not isinstance(value, (str, int)):
        raise ValueError("Money must be supplied as a decimal string or integer.")
    return str(value)


class JournalLineRequest(BaseModel):
    account_id: UUID
    debit: Annotated[str, BeforeValidator(_decimal_text)] = "0"
    credit: Annotated[str, BeforeValidator(_decimal_text)] = "0"
    description: str | None = Field(default=None, max_length=500)


class JournalDraftRequest(BaseModel):
    configuration_id: UUID
    fiscal_period_id: UUID
    accounting_date: date
    memo: str = Field(min_length=1, max_length=500)
    lines: list[JournalLineRequest] = Field(min_length=2, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("memo")
    @classmethod
    def normalize_memo(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Memo must not be blank.")
        return normalized


class ApprovalRequest(BaseModel):
    expected_version: int = Field(ge=1)
    approval_reference: str | None = Field(default=None, max_length=200)


class PeriodTransitionRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    expected_status: str


class ReversalRequest(BaseModel):
    fiscal_period_id: UUID
    accounting_date: date
    reason: str = Field(min_length=3, max_length=500)


def _lines(payload: list[JournalLineRequest]) -> list[LineValue]:
    return [
        LineValue(x.account_id, decimal_amount(x.debit), decimal_amount(x.credit), x.description)
        for x in payload
    ]


def _entry_response(
    entry: JournalEntryModel,
    lines: list[JournalEntryLineModel],
    *,
    reversed_entry: bool = False,
) -> dict[str, object]:
    return {
        "id": str(entry.id),
        "business_id": str(entry.business_id),
        "configuration_id": str(entry.configuration_id),
        "fiscal_period_id": str(entry.fiscal_period_id),
        "accounting_date": entry.accounting_date.isoformat(),
        "memo": entry.memo,
        "status": entry.status,
        "lifecycle_status": "REVERSED" if reversed_entry else entry.status,
        "version": entry.version,
        "posting_method": entry.posting_method,
        "reverses_entry_id": str(entry.reverses_entry_id) if entry.reverses_entry_id else None,
        "lines": [
            {
                "id": str(x.id),
                "line_number": x.line_number,
                "account_id": str(x.account_id),
                "description": x.description,
                "debit": str(x.debit),
                "credit": str(x.credit),
                "currency": x.currency,
            }
            for x in lines
        ],
        "debit_total": str(sum((x.debit for x in lines), Decimal("0"))),
        "credit_total": str(sum((x.credit for x in lines), Decimal("0"))),
    }


@router.get("/accounts")
async def list_accounts(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    config = await _latest_config(session, context.business.id)
    if config is None or config.chart_of_accounts_version_id is None:
        return {"items": [], "approval_status": "PENDING_BUSINESS_APPROVAL"}
    accounts = list(
        await session.scalars(
            select(AccountingAccountModel)
            .where(AccountingAccountModel.catalog_version_id == config.chart_of_accounts_version_id)
            .order_by(AccountingAccountModel.code)
        )
    )
    return {
        "items": [
            {"id": str(a.id), "code": a.code, "name": a.name, "active": a.is_active}
            for a in accounts
        ]
    }


@router.post("/journal-entries", status_code=201)
async def create_journal(
    payload: JournalDraftRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.EDIT_DRAFT_JOURNALS))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    lines = _lines(payload.lines)
    config = await _configuration(session, payload.configuration_id, context.business.id)
    draft_scale = config.currency_scale if config.rounding_approval_status == "APPROVED" else 4
    validate_lines(lines, draft_scale)
    if config.chart_of_accounts_version_id is None:
        raise HTTPException(409, "Accounting configuration has no chart of accounts.")
    await lock_business(session, context.business.id)
    await require_locked_permission(
        session, context.business.id, user.id, Permission.EDIT_DRAFT_JOURNALS
    )
    await validate_period(
        session,
        context.business.id,
        config.id,
        payload.fiscal_period_id,
        payload.accounting_date,
        lock=True,
    )
    await validate_accounts(session, config.chart_of_accounts_version_id, lines)
    now = datetime.now(UTC)
    entry = JournalEntryModel(
        id=uuid4(),
        business_id=context.business.id,
        configuration_id=config.id,
        chart_version_id=config.chart_of_accounts_version_id,
        fiscal_period_id=payload.fiscal_period_id,
        accounting_date=payload.accounting_date,
        memo=payload.memo.strip(),
        status="DRAFT",
        posting_method=None,
        source_type=None,
        source_id=None,
        operation_kind=None,
        allocation_key=None,
        reverses_entry_id=None,
        version=1,
        created_by_user_id=user.id,
        approved_by_user_id=None,
        approved_at=None,
        approval_reference=None,
        posted_by_user_id=None,
        posted_by_type=None,
        posted_at=None,
        automation_policy_version=None,
        created_at=now,
        updated_at=now,
    )
    session.add(entry)
    await session.flush()
    add_lines(session, entry, lines, config.base_currency)
    audit(
        session,
        user.id,
        context.business.id,
        "journal.draft_created",
        request.state.request_id,
        {"journal_entry_id": str(entry.id)},
    )
    await session.commit()
    return _entry_response(entry, [*[]]) | {
        "lines": [
            {
                "line_number": i,
                "account_id": str(x.account_id),
                "debit": str(x.debit),
                "credit": str(x.credit),
                "description": x.description,
                "currency": config.base_currency,
            }
            for i, x in enumerate(lines, 1)
        ],
        "debit_total": str(sum((x.debit for x in lines), Decimal("0"))),
        "credit_total": str(sum((x.credit for x in lines), Decimal("0"))),
    }


@router.get("/journal-entries/{entry_id}")
async def get_journal(
    entry_id: UUID,
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    entry = await _entry(session, context.business.id, entry_id)
    lines = list(
        await session.scalars(
            select(JournalEntryLineModel)
            .where(JournalEntryLineModel.journal_entry_id == entry.id)
            .order_by(JournalEntryLineModel.line_number)
        )
    )
    has_reversal = await session.scalar(
        select(JournalEntryModel.id)
        .where(JournalEntryModel.business_id == context.business.id)
        .where(JournalEntryModel.reverses_entry_id == entry.id)
        .limit(1)
    )
    return _entry_response(entry, lines, reversed_entry=has_reversal is not None)


@router.put("/journal-entries/{entry_id}")
async def update_journal(
    entry_id: UUID,
    payload: JournalDraftRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.EDIT_DRAFT_JOURNALS))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    from sqlalchemy import delete

    entry = await _entry(session, context.business.id, entry_id)
    await lock_business(session, context.business.id)
    await require_locked_permission(
        session, context.business.id, user.id, Permission.EDIT_DRAFT_JOURNALS
    )
    entry = await _entry(session, context.business.id, entry_id, lock=True, refresh=True)
    if entry.status != "DRAFT":
        raise HTTPException(409, "Only draft journal entries may be edited.")
    if payload.expected_version != entry.version:
        raise HTTPException(409, "Journal entry version is stale.")
    lines = _lines(payload.lines)
    config = await _configuration(session, payload.configuration_id, context.business.id)
    draft_scale = config.currency_scale if config.rounding_approval_status == "APPROVED" else 4
    validate_lines(lines, draft_scale)
    if (
        config.id != entry.configuration_id
        or config.chart_of_accounts_version_id != entry.chart_version_id
    ):
        raise HTTPException(409, "Changing the draft chart configuration requires a new entry.")
    if payload.fiscal_period_id != entry.fiscal_period_id:
        raise HTTPException(409, "Changing the draft fiscal period requires a new entry.")
    await validate_period(
        session,
        context.business.id,
        config.id,
        payload.fiscal_period_id,
        payload.accounting_date,
        lock=True,
    )
    await validate_accounts(session, config.chart_of_accounts_version_id, lines)
    await session.execute(
        delete(JournalEntryLineModel).where(JournalEntryLineModel.journal_entry_id == entry.id)
    )
    entry.fiscal_period_id = payload.fiscal_period_id
    entry.accounting_date = payload.accounting_date
    entry.memo = payload.memo.strip()
    entry.version += 1
    entry.updated_at = datetime.now(UTC)
    add_lines(session, entry, lines, config.base_currency)
    audit(
        session,
        user.id,
        context.business.id,
        "journal.draft_updated",
        request.state.request_id,
        {"journal_entry_id": str(entry.id), "version": entry.version},
    )
    await session.commit()
    return await get_journal(entry.id, context, session)


@router.post("/journal-entries/{entry_id}/submit")
async def submit_journal(
    entry_id: UUID,
    expected_version: int,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.EDIT_DRAFT_JOURNALS))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    entry = await _entry(session, context.business.id, entry_id)
    await lock_business(session, context.business.id)
    await require_locked_permission(
        session, context.business.id, user.id, Permission.EDIT_DRAFT_JOURNALS
    )
    entry = await _entry(session, context.business.id, entry_id, lock=True, refresh=True)
    await validate_period(
        session,
        context.business.id,
        entry.configuration_id,
        entry.fiscal_period_id,
        entry.accounting_date,
        lock=True,
    )
    if entry.status != "DRAFT" or entry.version != expected_version:
        raise HTTPException(409, "Journal is not an editable draft or its version is stale.")
    lines = list(
        await session.scalars(
            select(JournalEntryLineModel).where(JournalEntryLineModel.journal_entry_id == entry.id)
        )
    )
    config = await _configuration(session, entry.configuration_id, context.business.id)
    draft_scale = config.currency_scale if config.rounding_approval_status == "APPROVED" else 4
    validate_lines(
        [LineValue(x.account_id, x.debit, x.credit, x.description) for x in lines],
        draft_scale,
    )
    entry.status = "REVIEW_REQUIRED"
    entry.version += 1
    entry.updated_at = datetime.now(UTC)
    audit(
        session,
        user.id,
        context.business.id,
        "journal.submitted",
        request.state.request_id,
        {"journal_entry_id": str(entry.id)},
    )
    await session.commit()
    return _entry_response(entry, lines)


@router.post("/journal-entries/{entry_id}/approve")
async def approve_journal(
    entry_id: UUID,
    payload: ApprovalRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.APPROVE_JOURNALS))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    entry = await _entry(session, context.business.id, entry_id)
    await lock_business(session, context.business.id)
    await require_locked_permission(
        session, context.business.id, user.id, Permission.APPROVE_JOURNALS
    )
    entry = await _entry(session, context.business.id, entry_id, lock=True, refresh=True)
    await validate_period(
        session,
        context.business.id,
        entry.configuration_id,
        entry.fiscal_period_id,
        entry.accounting_date,
        lock=True,
    )
    if entry.status != "REVIEW_REQUIRED" or entry.version != payload.expected_version:
        raise HTTPException(409, "Journal is not awaiting approval or its version is stale.")
    entry.status = "APPROVED"
    entry.approved_by_user_id = user.id
    entry.approved_at = datetime.now(UTC)
    entry.approval_reference = payload.approval_reference
    entry.version += 1
    entry.updated_at = datetime.now(UTC)
    audit(
        session,
        user.id,
        context.business.id,
        "journal.approved",
        request.state.request_id,
        {"journal_entry_id": str(entry.id)},
    )
    await session.commit()
    lines = list(
        await session.scalars(
            select(JournalEntryLineModel)
            .where(JournalEntryLineModel.journal_entry_id == entry.id)
            .order_by(JournalEntryLineModel.line_number)
        )
    )
    return _entry_response(entry, lines)


@router.post("/journal-entries/{entry_id}/post")
async def post_journal(
    entry_id: UUID,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.MANAGE_LEDGER))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    entry = await _entry(session, context.business.id, entry_id, lock=False)
    entry, replay = await post_manual(
        session, entry, user.id, request.state.request_id, idempotency_key
    )
    await session.commit()
    result = await get_journal(entry.id, context, session)
    result["idempotent_replay"] = replay
    return result


@router.get("/fiscal-periods")
async def list_periods(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    periods = list(
        await session.scalars(
            select(FiscalPeriodModel)
            .where(FiscalPeriodModel.business_id == context.business.id)
            .order_by(FiscalPeriodModel.start_date)
        )
    )
    return {
        "items": [
            {
                "id": str(p.id),
                "configuration_id": str(p.configuration_id),
                "code": p.code,
                "start_date": p.start_date.isoformat(),
                "end_date": p.end_date.isoformat(),
                "status": p.status,
            }
            for p in periods
        ]
    }


@router.post("/fiscal-periods/{period_id}/lock")
async def lock_period(
    period_id: UUID,
    payload: PeriodTransitionRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.MANAGE_LEDGER))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await lock_business(session, context.business.id)
    await require_locked_permission(session, context.business.id, user.id, Permission.MANAGE_LEDGER)
    period = await session.scalar(
        select(FiscalPeriodModel)
        .where(
            FiscalPeriodModel.id == period_id, FiscalPeriodModel.business_id == context.business.id
        )
        .with_for_update()
    )
    if period is None:
        raise HTTPException(404, "Fiscal period was not found.")
    if period.status != payload.expected_status or period.status != "OPEN":
        raise HTTPException(409, "Fiscal period status changed or cannot be locked.")
    pending = await session.scalar(
        select(func.count())
        .select_from(JournalEntryModel)
        .where(
            JournalEntryModel.fiscal_period_id == period.id,
            JournalEntryModel.status.in_(["DRAFT", "REVIEW_REQUIRED", "APPROVED"]),
        )
    )
    pending_openings = await session.scalar(
        select(func.count())
        .select_from(OpeningBalanceBatchModel)
        .where(
            OpeningBalanceBatchModel.fiscal_period_id == period.id,
            OpeningBalanceBatchModel.status != "POSTED",
        )
    )
    if pending or pending_openings:
        raise HTTPException(
            409, "Resolve all unposted journals and opening balances before locking the period."
        )
    period.status = "LOCKED"
    period.locked_at = datetime.now(UTC)
    audit(
        session,
        user.id,
        context.business.id,
        "fiscal_period.locked",
        request.state.request_id,
        {"period_id": str(period.id), "reason": payload.reason},
    )
    await session.commit()
    return {"id": str(period.id), "status": period.status}


@router.post("/fiscal-periods/{period_id}/reopen")
async def reopen_period(
    period_id: UUID,
    payload: PeriodTransitionRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.MANAGE_LEDGER))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await lock_business(session, context.business.id)
    await require_locked_permission(session, context.business.id, user.id, Permission.MANAGE_LEDGER)
    period = await session.scalar(
        select(FiscalPeriodModel)
        .where(
            FiscalPeriodModel.id == period_id, FiscalPeriodModel.business_id == context.business.id
        )
        .with_for_update()
    )
    if period is None:
        raise HTTPException(404, "Fiscal period was not found.")
    if period.status != payload.expected_status or period.status != "LOCKED":
        raise HTTPException(409, "Fiscal period status changed or cannot be reopened.")
    period.status = "OPEN"
    period.locked_at = None
    audit(
        session,
        user.id,
        context.business.id,
        "fiscal_period.reopened",
        request.state.request_id,
        {"period_id": str(period.id), "reason": payload.reason},
    )
    await session.commit()
    return {"id": str(period.id), "status": period.status}


@router.get("/general-ledger")
async def general_ledger(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    period_id: UUID | None = None,
    account_id: UUID | None = None,
) -> dict[str, object]:
    stmt = (
        select(JournalEntryModel, JournalEntryLineModel)
        .join(JournalEntryLineModel, JournalEntryLineModel.journal_entry_id == JournalEntryModel.id)
        .where(
            JournalEntryModel.business_id == context.business.id,
            JournalEntryModel.status == "POSTED",
        )
    )
    if period_id:
        stmt = stmt.where(JournalEntryModel.fiscal_period_id == period_id)
    if account_id:
        stmt = stmt.where(JournalEntryLineModel.account_id == account_id)
    rows = (
        await session.execute(
            stmt.order_by(
                JournalEntryModel.accounting_date,
                JournalEntryModel.id,
                JournalEntryLineModel.line_number,
            )
        )
    ).all()
    return {
        "items": [
            {
                "journal_entry_id": str(e.id),
                "period_id": str(e.fiscal_period_id),
                "date": e.accounting_date.isoformat(),
                "memo": e.memo,
                "account_id": str(line.account_id),
                "debit": str(line.debit),
                "credit": str(line.credit),
                "currency": line.currency,
                "source_type": e.source_type or "JOURNAL",
            }
            for e, line in rows
        ]
    }


@router.get("/trial-balance")
async def trial_balance(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    period_id: UUID | None = None,
) -> dict[str, object]:
    stmt = (
        select(
            JournalEntryLineModel.account_id,
            func.sum(JournalEntryLineModel.debit),
            func.sum(JournalEntryLineModel.credit),
        )
        .join(JournalEntryModel, JournalEntryModel.id == JournalEntryLineModel.journal_entry_id)
        .where(
            JournalEntryModel.business_id == context.business.id,
            JournalEntryModel.status == "POSTED",
        )
    )
    if period_id:
        stmt = stmt.where(JournalEntryModel.fiscal_period_id == period_id)
    rows = (
        await session.execute(
            stmt.group_by(JournalEntryLineModel.account_id).order_by(
                JournalEntryLineModel.account_id
            )
        )
    ).all()
    items = [
        {"account_id": str(a), "debit": str(d or Decimal("0")), "credit": str(c or Decimal("0"))}
        for a, d, c in rows
    ]
    return {
        "period_id": str(period_id) if period_id else None,
        "items": items,
        "debit_total": str(sum((Decimal(x["debit"]) for x in items), Decimal("0"))),
        "credit_total": str(sum((Decimal(x["credit"]) for x in items), Decimal("0"))),
    }


@router.post("/journal-entries/{entry_id}/reverse", status_code=201)
async def reverse_journal(
    entry_id: UUID,
    payload: ReversalRequest,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.MANAGE_LEDGER))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await lock_business(session, context.business.id)
    await require_locked_permission(session, context.business.id, user.id, Permission.MANAGE_LEDGER)
    original = await _entry(session, context.business.id, entry_id)
    if original.status != "POSTED":
        raise HTTPException(409, "Only a posted journal entry may be reversed.")
    existing = await session.scalar(
        select(JournalEntryModel).where(
            JournalEntryModel.business_id == context.business.id,
            JournalEntryModel.reverses_entry_id == original.id,
        )
    )
    if existing:
        if (
            existing.source_id == idempotency_key
            and existing.accounting_date == payload.accounting_date
            and existing.fiscal_period_id == payload.fiscal_period_id
            and existing.memo == f"Reversal: {payload.reason}"
        ):
            return await get_journal(existing.id, context, session)
        if existing.source_id == idempotency_key:
            raise HTTPException(
                409, "Idempotency key was already used with a different reversal payload."
            )
        raise HTTPException(409, "This journal entry has already been reversed.")
    config = await _configuration(session, original.configuration_id, context.business.id)
    await require_postable_configuration(session, config)
    await validate_period(
        session,
        context.business.id,
        config.id,
        payload.fiscal_period_id,
        payload.accounting_date,
        lock=True,
    )
    original = await _entry(session, context.business.id, entry_id, lock=True)
    original_lines = list(
        await session.scalars(
            select(JournalEntryLineModel)
            .where(JournalEntryLineModel.journal_entry_id == original.id)
            .order_by(JournalEntryLineModel.line_number)
        )
    )
    reversal_lines = [
        LineValue(x.account_id, x.credit, x.debit, x.description) for x in original_lines
    ]
    now = datetime.now(UTC)
    reversal = JournalEntryModel(
        id=uuid4(),
        business_id=context.business.id,
        configuration_id=config.id,
        chart_version_id=original.chart_version_id,
        fiscal_period_id=payload.fiscal_period_id,
        accounting_date=payload.accounting_date,
        memo=f"Reversal: {payload.reason}",
        status="APPROVED",
        posting_method="MANUAL_APPROVAL",
        source_type="REVERSAL",
        source_id=idempotency_key,
        operation_kind="JOURNAL_POST",
        allocation_key="primary",
        reverses_entry_id=original.id,
        version=1,
        created_by_user_id=user.id,
        approved_by_user_id=user.id,
        approved_at=now,
        approval_reference=payload.reason,
        posted_by_user_id=None,
        posted_by_type=None,
        posted_at=None,
        automation_policy_version=None,
        created_at=now,
        updated_at=now,
    )
    session.add(reversal)
    add_lines(session, reversal, reversal_lines, config.base_currency)
    await session.flush()
    reversal, _ = await post_manual(
        session, reversal, user.id, request.state.request_id, idempotency_key
    )
    audit(
        session,
        user.id,
        context.business.id,
        "journal.reversed",
        request.state.request_id,
        {
            "original_entry_id": str(original.id),
            "reversal_entry_id": str(reversal.id),
            "reason": payload.reason,
        },
    )
    await session.commit()
    return await get_journal(reversal.id, context, session)


async def _latest_config(
    session: AsyncSession, business_id: UUID
) -> AccountingConfigurationModel | None:
    return await session.scalar(
        select(AccountingConfigurationModel)
        .where(AccountingConfigurationModel.business_id == business_id)
        .order_by(AccountingConfigurationModel.version.desc())
        .limit(1)
    )


async def _configuration(
    session: AsyncSession, config_id: UUID, business_id: UUID
) -> AccountingConfigurationModel:
    config = await session.scalar(
        select(AccountingConfigurationModel).where(
            AccountingConfigurationModel.id == config_id,
            AccountingConfigurationModel.business_id == business_id,
        )
    )
    if config is None:
        raise HTTPException(404, "Accounting configuration was not found.")
    return config


async def _entry(
    session: AsyncSession,
    business_id: UUID,
    entry_id: UUID,
    lock: bool = False,
    refresh: bool = False,
) -> JournalEntryModel:
    stmt = select(JournalEntryModel).where(
        JournalEntryModel.id == entry_id, JournalEntryModel.business_id == business_id
    )
    if lock:
        stmt = stmt.with_for_update()
    if refresh:
        stmt = stmt.execution_options(populate_existing=True)
    entry = await session.scalar(stmt)
    if entry is None:
        raise HTTPException(404, "Journal entry was not found.")
    return entry
