"""Business-scoped opening-balance draft import and concurrency-safe edits."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import PurePath
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, BeforeValidator, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application.accounting.engine import (
    LineValue,
    add_lines,
    audit,
    digest_payload,
    lock_business,
    outbox,
    require_locked_permission,
    require_postable_configuration,
    validate_accounts,
    validate_lines,
    validate_period,
)
from finpilot_ai_backend.application.opening_balances import (
    MAX_AMOUNT,
    OpeningFileError,
    OpeningLineInput,
    parse_opening_file,
)
from finpilot_ai_backend.domain.permissions import Permission
from finpilot_ai_backend.infrastructure.database.accounting_models import (
    AccountingAccountModel,
    AccountingPostingRecordModel,
    JournalEntryModel,
)
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingConfigurationModel,
    BusinessModel,
    FiscalPeriodModel,
    OpeningBalanceBatchModel,
    OpeningBalanceLineModel,
    SecurityAuditEventModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import (
    BusinessContext,
    business_context,
    require_business_permission,
)

router = APIRouter(prefix="/onboarding/opening-balances", tags=["onboarding"])


def _decimal_string(value: object) -> Decimal:
    if isinstance(value, float) or isinstance(value, bool):
        raise ValueError("Amounts must be decimal strings or integers, never floats.")
    try:
        return Decimal(str(value))
    except Exception as exc:
        raise ValueError("Amount is not a valid Decimal.") from exc


DecimalInput = Annotated[Decimal, BeforeValidator(_decimal_string)]


class OpeningBalanceLineRequest(BaseModel):
    account_code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    debit: DecimalInput = Field(ge=0, max_digits=20, decimal_places=4)
    credit: DecimalInput = Field(ge=0, max_digits=20, decimal_places=4)
    currency: str = Field(default="VND", min_length=3, max_length=3, pattern="^[A-Z]{3}$")


class OpeningBalanceLinesRequest(BaseModel):
    expected_version: int = Field(ge=1)
    lines: list[OpeningBalanceLineRequest] = Field(min_length=1, max_length=10_000)


class ZeroBalanceRequest(BaseModel):
    scope_key: str = Field(min_length=1, max_length=64, pattern="^[A-Za-z0-9._:-]+$")
    expected_version: int = Field(default=0, ge=0)
    fiscal_period_id: UUID | None = None


class OpeningConfirmationRequest(BaseModel):
    expected_version: int = Field(ge=1)
    accounting_date: datetime


@router.post("/import", status_code=201)
async def import_opening_balances(
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.CONFIGURE_ACCOUNTING))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    file: Annotated[UploadFile, File()],
    scope_key: Annotated[str, Form(min_length=1, max_length=64, pattern="^[A-Za-z0-9._:-]+$")],
    fiscal_period_id: Annotated[UUID | None, Form()] = None,
) -> dict[str, object]:
    content = await file.read(10 * 1024 * 1024 + 1)
    try:
        parsed = parse_opening_file(file.filename or "", content)
    except OpeningFileError as exc:
        raise HTTPException(
            422, {"code": "opening_file_invalid", "row_errors": exc.errors}
        ) from exc
    # Lock the tenant row so competing creations for the same scope serialize before INSERT.
    await session.scalar(
        select(BusinessModel).where(BusinessModel.id == context.business.id).with_for_update()
    )
    period = await _require_open_period(session, context.business.id, fiscal_period_id)
    configuration = await session.scalar(
        select(AccountingConfigurationModel)
        .where(AccountingConfigurationModel.business_id == context.business.id)
        .order_by(AccountingConfigurationModel.version.desc())
        .limit(1)
    )
    existing = await session.scalar(
        select(OpeningBalanceBatchModel).where(
            OpeningBalanceBatchModel.business_id == context.business.id,
            OpeningBalanceBatchModel.scope_key == scope_key,
        )
    )
    if existing is not None:
        raise HTTPException(409, "An opening-balance draft already exists for this scope.")
    now = datetime.now(UTC)
    batch = OpeningBalanceBatchModel(
        id=uuid4(),
        business_id=context.business.id,
        configuration_id=configuration.id if configuration else None,
        fiscal_period_id=period.id if period else None,
        scope_key=scope_key,
        version=1,
        status="DRAFT",
        source_filename=PurePath(file.filename or "opening.csv").name[:255],
        currency="VND",
        debit_total=parsed.debit_total,
        credit_total=parsed.credit_total,
        zero_balance_confirmed_by_user_id=None,
        zero_balance_confirmed_at=None,
        posted_at=None,
        created_at=now,
        updated_at=now,
    )
    session.add(batch)
    session.add_all(_line_model(batch.id, line) for line in parsed.lines)
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="opening_balance.imported",
            request_id=request.state.request_id,
            metadata_json=json.dumps(
                {"batch_id": str(batch.id), "line_count": parsed.row_count}, separators=(",", ":")
            ),
            created_at=now,
        )
    )
    await session.commit()
    pending_checks = ["account_code_validation_pending_business_approval"]
    if period is None:
        pending_checks.append("fiscal_period_validation_pending_configuration")
    return _batch_response(
        batch,
        pending_checks=pending_checks,
    )


@router.put("/{batch_id}/lines")
async def update_opening_balance_lines(
    batch_id: UUID,
    payload: OpeningBalanceLinesRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.CONFIGURE_ACCOUNTING))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    batch = await session.scalar(
        select(OpeningBalanceBatchModel)
        .where(
            OpeningBalanceBatchModel.id == batch_id,
            OpeningBalanceBatchModel.business_id == context.business.id,
        )
        .with_for_update()
    )
    if batch is None:
        raise HTTPException(404, "Opening-balance draft was not found.")
    if batch.version != payload.expected_version:
        raise HTTPException(409, "Opening-balance draft version is stale.")
    if batch.status != "DRAFT":
        raise HTTPException(409, "Only a draft opening batch can be edited.")
    lines, debit_total, credit_total = _validate_request_lines(payload.lines)
    if debit_total != credit_total:
        raise HTTPException(
            422,
            {
                "code": "opening_balances_unbalanced",
                "debit_total": str(debit_total),
                "credit_total": str(credit_total),
            },
        )
    await _require_open_period(session, context.business.id, batch.fiscal_period_id)
    now = datetime.now(UTC)
    await session.execute(
        delete(OpeningBalanceLineModel).where(OpeningBalanceLineModel.batch_id == batch.id)
    )
    session.add_all(_line_model(batch.id, line) for line in lines)
    batch.debit_total = debit_total
    batch.credit_total = credit_total
    batch.version += 1
    batch.status = "DRAFT"
    batch.updated_at = now
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="opening_balance.draft_updated",
            request_id=request.state.request_id,
            metadata_json=json.dumps({"batch_id": str(batch.id)}, separators=(",", ":")),
            created_at=now,
        )
    )
    await session.commit()
    pending_checks = ["account_code_validation_pending_business_approval"]
    if batch.fiscal_period_id is None:
        pending_checks.append("fiscal_period_validation_pending_configuration")
    return _batch_response(
        batch,
        pending_checks=pending_checks,
    )


@router.post("/zero-confirmation", status_code=201)
async def confirm_zero_opening_balance(
    payload: ZeroBalanceRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.CONFIGURE_ACCOUNTING))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await session.scalar(
        select(BusinessModel).where(BusinessModel.id == context.business.id).with_for_update()
    )
    period = await _require_open_period(session, context.business.id, payload.fiscal_period_id)
    batch = await session.scalar(
        select(OpeningBalanceBatchModel)
        .where(
            OpeningBalanceBatchModel.business_id == context.business.id,
            OpeningBalanceBatchModel.scope_key == payload.scope_key,
        )
        .with_for_update()
    )
    if batch is not None and batch.status == "ZERO_PENDING_POSTING":
        return _batch_response(batch, pending_checks=["ledger_posting_waits_for_p04"])
    if batch is None and payload.expected_version != 0:
        raise HTTPException(409, "Opening-balance draft version is stale.")
    if batch is not None:
        if batch.version != payload.expected_version:
            raise HTTPException(409, "Opening-balance draft version is stale.")
        if batch.status != "DRAFT" or batch.debit_total != 0 or batch.credit_total != 0:
            raise HTTPException(409, "This opening-balance scope contains nonzero draft balances.")
        line_count = await session.scalar(
            select(OpeningBalanceLineModel.id)
            .where(OpeningBalanceLineModel.batch_id == batch.id)
            .limit(1)
        )
        if line_count is not None:
            raise HTTPException(409, "Remove draft lines before confirming zero opening balances.")
    else:
        now = datetime.now(UTC)
        configuration = await session.scalar(
            select(AccountingConfigurationModel)
            .where(AccountingConfigurationModel.business_id == context.business.id)
            .order_by(AccountingConfigurationModel.version.desc())
            .limit(1)
        )
        batch = OpeningBalanceBatchModel(
            id=uuid4(),
            business_id=context.business.id,
            configuration_id=configuration.id if configuration else None,
            fiscal_period_id=period.id if period else None,
            scope_key=payload.scope_key,
            version=1,
            status="DRAFT",
            source_filename=None,
            currency="VND",
            debit_total=Decimal(0),
            credit_total=Decimal(0),
            zero_balance_confirmed_by_user_id=None,
            zero_balance_confirmed_at=None,
            posted_at=None,
            created_at=now,
            updated_at=now,
        )
        session.add(batch)
        await session.flush()
    now = datetime.now(UTC)
    batch.status = "ZERO_PENDING_POSTING"
    batch.zero_balance_confirmed_by_user_id = user.id
    batch.zero_balance_confirmed_at = now
    batch.version += 1
    batch.updated_at = now
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="opening_balance.zero_confirmed",
            request_id=request.state.request_id,
            metadata_json=json.dumps({"batch_id": str(batch.id)}, separators=(",", ":")),
            created_at=now,
        )
    )
    await session.commit()
    return _batch_response(batch, pending_checks=["ledger_posting_waits_for_p04"])


@router.get("")
async def list_opening_balance_drafts(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, object]]:
    batches = (
        await session.scalars(
            select(OpeningBalanceBatchModel)
            .where(OpeningBalanceBatchModel.business_id == context.business.id)
            .order_by(OpeningBalanceBatchModel.created_at.desc())
            .limit(100)
        )
    ).all()
    return [_batch_response(batch, pending_checks=[]) for batch in batches]


@router.post("/{batch_id}/confirm")
async def confirm_and_post_opening_balance(
    batch_id: UUID,
    payload: OpeningConfirmationRequest,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.MANAGE_LEDGER))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    # Replays are allowed even after status becomes POSTED; business lock serializes
    # requests and the batch revision/digest binds the idempotency receipt.
    await lock_business(session, context.business.id)
    await require_locked_permission(session, context.business.id, user.id, Permission.MANAGE_LEDGER)
    batch = await session.scalar(
        select(OpeningBalanceBatchModel).where(
            OpeningBalanceBatchModel.id == batch_id,
            OpeningBalanceBatchModel.business_id == context.business.id,
        )
    )
    if batch is None:
        raise HTTPException(404, "Opening-balance batch was not found.")
    if batch.configuration_id is None or batch.fiscal_period_id is None:
        raise HTTPException(
            409,
            "Opening balance requires a configured accounting configuration and fiscal period.",
        )
    config = await session.get(AccountingConfigurationModel, batch.configuration_id)
    if config is None or config.business_id != batch.business_id:
        raise HTTPException(409, "Opening-balance accounting configuration is unavailable.")
    await validate_period(
        session,
        batch.business_id,
        config.id,
        batch.fiscal_period_id,
        payload.accounting_date.date(),
        lock=True,
    )
    # Source row is locked only after tenant and period locks, matching the
    # posting and period-close protocol.
    batch = await session.scalar(
        select(OpeningBalanceBatchModel)
        .where(
            OpeningBalanceBatchModel.id == batch_id,
            OpeningBalanceBatchModel.business_id == context.business.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if batch is None:
        raise HTTPException(404, "Opening-balance batch was not found.")
    lines = list(
        await session.scalars(
            select(OpeningBalanceLineModel)
            .where(OpeningBalanceLineModel.batch_id == batch.id)
            .order_by(OpeningBalanceLineModel.line_number)
        )
    )
    fingerprint = digest_payload(
        {
            "batch_id": str(batch.id),
            "version": batch.version - 1 if batch.status == "POSTED" else batch.version,
            "configuration_id": str(batch.configuration_id),
            "period_id": str(batch.fiscal_period_id),
            "accounting_date": payload.accounting_date.date().isoformat(),
            "lines": [
                {
                    "line": x.line_number,
                    "account_code": x.account_code,
                    "debit": str(x.debit),
                    "credit": str(x.credit),
                    "currency": x.currency,
                }
                for x in lines
            ],
        }
    )
    receipt = await session.scalar(
        select(AccountingPostingRecordModel).where(
            AccountingPostingRecordModel.business_id == context.business.id,
            AccountingPostingRecordModel.operation_kind == "OPENING_POST",
            AccountingPostingRecordModel.idempotency_key == idempotency_key,
        )
    )
    if receipt:
        if receipt.payload_digest != fingerprint or receipt.opening_balance_batch_id != batch.id:
            raise HTTPException(
                409, "Idempotency key was already used with a different opening payload."
            )
        return {
            "batch_id": str(batch.id),
            "status": "POSTED",
            "journal_entry_id": str(receipt.journal_entry_id) if receipt.journal_entry_id else None,
            "idempotent_replay": True,
        }
    if batch.version != payload.expected_version:
        raise HTTPException(409, "Opening-balance version is stale.")
    if batch.status not in {"DRAFT", "VALIDATED", "ZERO_PENDING_POSTING"}:
        raise HTTPException(409, "Opening-balance batch is not ready for confirmation.")
    chart = await require_postable_configuration(session, config)
    accounting_date = payload.accounting_date.date()
    account_by_code = {
        account.code: account
        for account in await session.scalars(
            select(AccountingAccountModel).where(
                AccountingAccountModel.catalog_version_id == chart.id,
                AccountingAccountModel.is_active.is_(True),
            )
        )
    }
    if batch.status == "ZERO_PENDING_POSTING":
        if lines or batch.debit_total != 0 or batch.credit_total != 0:
            raise HTTPException(409, "Zero opening confirmation contains nonzero balances.")
        posting_lines: list[LineValue] = []
    else:
        if not lines:
            raise HTTPException(422, "Opening-balance batch has no lines.")
        if any(line.currency != config.base_currency for line in lines):
            raise HTTPException(
                422, "Opening balance line currency must match approved base currency."
            )
        missing = sorted({line.account_code for line in lines} - account_by_code.keys())
        if missing:
            raise HTTPException(422, {"code": "opening_account_invalid", "account_codes": missing})
        posting_lines = [
            LineValue(
                account_by_code[line.account_code].id, line.debit, line.credit, line.description
            )
            for line in lines
        ]
        validate_lines(posting_lines, config.currency_scale)
        if (
            sum((line.debit for line in lines), Decimal("0")) != batch.debit_total
            or sum((line.credit for line in lines), Decimal("0")) != batch.credit_total
        ):
            raise HTTPException(409, "Opening-balance stored totals do not match its lines.")
        await validate_accounts(session, chart.id, posting_lines)
    now = datetime.now(UTC)
    journal = None
    if posting_lines:
        journal = JournalEntryModel(
            id=uuid4(),
            business_id=batch.business_id,
            configuration_id=config.id,
            chart_version_id=chart.id,
            fiscal_period_id=batch.fiscal_period_id,
            accounting_date=accounting_date,
            memo=f"Opening balances: {batch.scope_key}",
            status="APPROVED",
            posting_method="MANUAL_APPROVAL",
            source_type="OPENING_BALANCE",
            source_id=str(batch.id),
            operation_kind="OPENING_POST",
            allocation_key="primary",
            reverses_entry_id=None,
            version=1,
            created_by_user_id=user.id,
            approved_by_user_id=user.id,
            approved_at=now,
            approval_reference=f"Opening batch {batch.id}",
            posted_by_user_id=None,
            posted_by_type=None,
            posted_at=None,
            automation_policy_version=None,
            created_at=now,
            updated_at=now,
        )
        session.add(journal)
        await session.flush()
        add_lines(session, journal, posting_lines, config.base_currency)
        await session.flush()
    session.add(
        AccountingPostingRecordModel(
            id=uuid4(),
            business_id=batch.business_id,
            journal_entry_id=journal.id if journal else None,
            opening_balance_batch_id=batch.id,
            source_type="OPENING_BALANCE",
            source_id=str(batch.id),
            operation_kind="OPENING_POST",
            allocation_key="primary",
            idempotency_key=idempotency_key,
            payload_digest=fingerprint,
            posting_method="MANUAL_APPROVAL",
            posted_by_type="USER",
            actor_user_id=user.id,
            automation_policy_version=None,
            created_at=now,
        )
    )
    audit(
        session,
        user.id,
        batch.business_id,
        "opening_balance.posted",
        request.state.request_id,
        {
            "batch_id": str(batch.id),
            "journal_entry_id": str(journal.id) if journal else None,
            "digest": fingerprint,
        },
    )
    outbox(
        session, batch.business_id, journal.id if journal else batch.id, "opening_balance.posted"
    )
    await session.flush()
    if journal is not None:
        journal.status = "POSTED"
        journal.posted_by_user_id = user.id
        journal.posted_by_type = "USER"
        journal.posted_at = now
    batch.status = "POSTED"
    batch.posted_at = now
    batch.version += 1
    batch.updated_at = now
    await session.commit()
    return {
        "batch_id": str(batch.id),
        "status": batch.status,
        "journal_entry_id": str(journal.id) if journal else None,
        "zero_balance": journal is None,
        "idempotent_replay": False,
    }


async def _require_open_period(
    session: AsyncSession, business_id: UUID, period_id: UUID | None
) -> FiscalPeriodModel | None:
    if period_id is None:
        return None
    period = await session.scalar(
        select(FiscalPeriodModel).where(
            FiscalPeriodModel.id == period_id,
            FiscalPeriodModel.business_id == business_id,
        )
    )
    if period is None:
        raise HTTPException(404, "Fiscal period was not found.")
    if period.status != "OPEN":
        raise HTTPException(409, "Opening balances cannot be written to a locked or closed period.")
    return period


def _validate_request_lines(
    payload_lines: list[OpeningBalanceLineRequest],
) -> tuple[list[OpeningLineInput], Decimal, Decimal]:
    rows: list[OpeningLineInput] = []
    debit_total = Decimal(0)
    credit_total = Decimal(0)
    for index, item in enumerate(payload_lines, start=1):
        if item.currency != "VND":
            raise HTTPException(422, "Only VND is supported for MVP opening balances.")
        if (item.debit > 0 and item.credit > 0) or (item.debit == 0 and item.credit == 0):
            raise HTTPException(422, {"row": index, "code": "one_nonzero_side_required"})
        debit_total += item.debit
        credit_total += item.credit
        if debit_total > MAX_AMOUNT or credit_total > MAX_AMOUNT:
            raise HTTPException(422, {"row": index, "code": "total_amount_out_of_range"})
        rows.append(
            OpeningLineInput(
                line_number=index,
                account_code=item.account_code,
                description=item.description,
                debit=item.debit,
                credit=item.credit,
                currency=item.currency,
                raw_row_json=item.model_dump_json(),
            )
        )
    return rows, debit_total, credit_total


def _line_model(batch_id: UUID, item: OpeningLineInput) -> OpeningBalanceLineModel:
    return OpeningBalanceLineModel(
        id=uuid4(),
        batch_id=batch_id,
        line_number=item.line_number,
        account_code=item.account_code,
        description=item.description,
        debit=item.debit,
        credit=item.credit,
        currency=item.currency,
        raw_row_json=item.raw_row_json,
    )


def _batch_response(
    batch: OpeningBalanceBatchModel, *, pending_checks: list[str]
) -> dict[str, object]:
    return {
        "batch_id": str(batch.id),
        "scope_key": batch.scope_key,
        "version": batch.version,
        "status": batch.status,
        "currency": batch.currency,
        "debit_total": str(batch.debit_total),
        "credit_total": str(batch.credit_total),
        "pending_checks": pending_checks,
        "posted_at": batch.posted_at.isoformat() if batch.posted_at else None,
    }
