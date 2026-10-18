"""Double-entry accounting rules and append-only posting services."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.domain.permissions import Permission, has_permission
from finpilot_ai_backend.infrastructure.database.accounting_models import (
    AccountingAccountModel,
    AccountingOutboxEventModel,
    AccountingPostingRecordModel,
    JournalEntryLineModel,
    JournalEntryModel,
)
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingCatalogVersionModel,
    AccountingConfigurationModel,
    BusinessModel,
    FiscalPeriodModel,
    SecurityAuditEventModel,
    UserBusinessAccessModel,
)


@dataclass(frozen=True, slots=True)
class LineValue:
    account_id: UUID
    debit: Decimal
    credit: Decimal
    description: str | None = None


@dataclass(frozen=True, slots=True)
class AutomationPostingAuthorization:
    """Opaque authorization contract supplied only by a future policy engine."""

    policy_version: str
    source_type: str
    source_id: str
    authorized: bool


def decimal_amount(value: Any) -> Decimal:
    if isinstance(value, (float, bool)):
        raise HTTPException(422, "Money must be supplied as a decimal string or integer.")
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise HTTPException(422, "Invalid decimal amount.") from exc
    if (
        not result.is_finite()
        or result < 0
        or result > Decimal("9999999999999999.9999")
        or result.as_tuple().exponent < -4
    ):
        raise HTTPException(422, "Amount is outside NUMERIC(20,4) range or has excess precision.")
    return result


def validate_lines(lines: list[LineValue], currency_scale: int = 4) -> None:
    if len(lines) < 2:
        raise HTTPException(422, "A journal entry must contain at least two lines.")
    debit = sum((line.debit for line in lines), Decimal("0"))
    credit = sum((line.credit for line in lines), Decimal("0"))
    if debit <= 0 or debit != credit:
        raise HTTPException(422, "Journal debits and credits must be equal and greater than zero.")
    maximum = Decimal("9999999999999999.9999")
    if debit > maximum or credit > maximum:
        raise HTTPException(422, "Journal totals exceed the NUMERIC(20,4) range.")
    for line in lines:
        if (line.debit > 0) == (line.credit > 0):
            raise HTTPException(422, "Each journal line must have exactly one positive side.")
        quantum = Decimal(1).scaleb(-currency_scale)
        if (
            line.debit.quantize(quantum) != line.debit
            or line.credit.quantize(quantum) != line.credit
        ):
            raise HTTPException(422, "Amount exceeds the approved currency precision.")


def digest_payload(value: dict[str, Any]) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def require_postable_configuration(
    session: AsyncSession, config: AccountingConfigurationModel
) -> AccountingCatalogVersionModel:
    if (
        config.status != "ACTIVE"
        or config.approval_status != "APPROVED"
        or config.rounding_approval_status != "APPROVED"
        or not config.regime_code
        or not config.rounding_rule_code
        or config.chart_of_accounts_version_id is None
        or config.report_template_version_id is None
    ):
        raise HTTPException(
            409,
            {
                "code": "accounting_configuration_blocked",
                "message": "G1/G2 accounting configuration is pending business approval.",
            },
        )
    # P03 accepts scale 0..6 and stores opening amounts at scale 4. Until G2 is approved,
    # this engine explicitly supports only VND with at most four decimal places.
    if config.base_currency != "VND" or config.currency_scale > 4:
        raise HTTPException(409, "The configured currency precision is unsupported by this engine.")
    chart = await session.get(AccountingCatalogVersionModel, config.chart_of_accounts_version_id)
    report = await session.get(AccountingCatalogVersionModel, config.report_template_version_id)
    if (
        chart is None
        or chart.catalog_type != "CHART_OF_ACCOUNTS"
        or chart.approval_status != "APPROVED"
        or report is None
        or report.catalog_type != "REPORT_TEMPLATES"
        or report.approval_status != "APPROVED"
    ):
        raise HTTPException(409, "The selected accounting catalogs have not been approved.")
    return chart


async def validate_period(
    session: AsyncSession,
    business_id: UUID,
    configuration_id: UUID,
    period_id: UUID,
    accounting_date: date,
    *,
    lock: bool = False,
) -> FiscalPeriodModel:
    stmt = select(FiscalPeriodModel).where(
        FiscalPeriodModel.id == period_id,
        FiscalPeriodModel.business_id == business_id,
        FiscalPeriodModel.configuration_id == configuration_id,
    )
    if lock:
        stmt = stmt.with_for_update()
    period = await session.scalar(stmt)
    if period is None:
        raise HTTPException(404, "Fiscal period was not found.")
    if period.status != "OPEN":
        raise HTTPException(
            409, "Posting is blocked because the fiscal period is locked or closed."
        )
    if accounting_date < period.start_date or accounting_date > period.end_date:
        raise HTTPException(422, "Accounting date must fall within the selected fiscal period.")
    return period


async def validate_accounts(session: AsyncSession, chart_id: UUID, lines: list[LineValue]) -> None:
    account_ids = {line.account_id for line in lines}
    accounts = list(
        await session.scalars(
            select(AccountingAccountModel).where(
                AccountingAccountModel.id.in_(account_ids),
                AccountingAccountModel.catalog_version_id == chart_id,
                AccountingAccountModel.is_active.is_(True),
            )
        )
    )
    if len(accounts) != len(account_ids):
        raise HTTPException(422, "One or more accounts are missing, inactive or outside the chart.")


async def lock_business(session: AsyncSession, business_id: UUID) -> None:
    business = await session.scalar(
        select(BusinessModel).where(BusinessModel.id == business_id).with_for_update()
    )
    if business is None:
        raise HTTPException(404, "Business was not found.")


async def require_locked_permission(
    session: AsyncSession,
    business_id: UUID,
    user_id: UUID,
    permission: Permission,
) -> None:
    membership = await session.scalar(
        select(UserBusinessAccessModel)
        .where(
            UserBusinessAccessModel.business_id == business_id,
            UserBusinessAccessModel.user_id == user_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if membership is None:
        raise HTTPException(404, "Business was not found.")
    if not has_permission(membership.role, permission):
        raise HTTPException(403, "Insufficient business permission.")


def add_lines(
    session: AsyncSession,
    entry: JournalEntryModel,
    lines: list[LineValue],
    currency: str,
) -> None:
    for index, line in enumerate(lines, 1):
        session.add(
            JournalEntryLineModel(
                id=uuid4(),
                journal_entry_id=entry.id,
                business_id=entry.business_id,
                chart_version_id=entry.chart_version_id,
                account_id=line.account_id,
                line_number=index,
                description=line.description,
                debit=line.debit,
                credit=line.credit,
                currency=currency,
            )
        )


def audit(
    session: AsyncSession,
    user_id: UUID | None,
    business_id: UUID,
    event_type: str,
    request_id: str,
    metadata: dict[str, Any],
) -> None:
    now = datetime.now(UTC)
    payload = json.dumps(metadata, sort_keys=True, separators=(",", ":"))
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user_id,
            business_id=business_id,
            event_type=event_type,
            request_id=request_id,
            metadata_json=payload,
            created_at=now,
        )
    )


def outbox(session: AsyncSession, business_id: UUID, aggregate_id: UUID, event: str) -> None:
    session.add(
        AccountingOutboxEventModel(
            id=uuid4(),
            business_id=business_id,
            aggregate_id=aggregate_id,
            event_type=event,
            payload_json=json.dumps({"aggregate_id": str(aggregate_id)}, separators=(",", ":")),
            created_at=datetime.now(UTC),
        )
    )


async def post_manual(
    session: AsyncSession,
    entry: JournalEntryModel,
    actor_id: UUID | None,
    request_id: str,
    idempotency_key: str,
    *,
    posting_method: str = "MANUAL_APPROVAL",
    actor_type: str = "USER",
    policy_version: str | None = None,
) -> tuple[JournalEntryModel, bool]:
    if posting_method not in {"AUTO", "MANUAL_APPROVAL"}:
        raise HTTPException(422, "Unsupported posting method.")
    if (posting_method == "MANUAL_APPROVAL" and (actor_id is None or actor_type != "USER")) or (
        posting_method == "AUTO"
        and (actor_id is not None or actor_type != "SYSTEM" or not policy_version)
    ):
        raise HTTPException(403, "Posting actor is not authorized for this posting method.")

    # Re-check access under the tenant lock even for completed-entry replays.
    await lock_business(session, entry.business_id)
    if actor_type == "USER" and actor_id is not None:
        await require_locked_permission(
            session, entry.business_id, actor_id, Permission.MANAGE_LEDGER
        )
    if entry.status == "POSTED":
        record = await session.scalar(
            select(AccountingPostingRecordModel).where(
                AccountingPostingRecordModel.journal_entry_id == entry.id
            )
        )
        if record and record.idempotency_key == idempotency_key:
            return entry, True
        raise HTTPException(409, "Journal entry has already been posted.")
    if entry.status != "APPROVED":
        raise HTTPException(409, "Only an approved journal entry may be posted.")

    # Required lock order: business -> period -> source/journal.
    await validate_period(
        session,
        entry.business_id,
        entry.configuration_id,
        entry.fiscal_period_id,
        entry.accounting_date,
        lock=True,
    )
    locked = await session.scalar(
        select(JournalEntryModel)
        .where(JournalEntryModel.id == entry.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if locked is None or locked.status != "APPROVED":
        if locked is not None and locked.status == "POSTED":
            prior = await session.scalar(
                select(AccountingPostingRecordModel).where(
                    AccountingPostingRecordModel.journal_entry_id == locked.id
                )
            )
            if prior is not None and prior.idempotency_key == idempotency_key:
                return locked, True
            raise HTTPException(409, "Journal entry has already been posted.")
        raise HTTPException(409, "Journal entry changed before posting.")
    config = await session.get(AccountingConfigurationModel, locked.configuration_id)
    if config is None:
        raise HTTPException(409, "Accounting configuration is unavailable.")
    chart = await require_postable_configuration(session, config)
    rows = list(
        await session.scalars(
            select(JournalEntryLineModel)
            .where(JournalEntryLineModel.journal_entry_id == locked.id)
            .order_by(JournalEntryLineModel.line_number)
        )
    )
    if any(row.currency != config.base_currency for row in rows):
        raise HTTPException(422, "All journal lines must use the approved base currency.")
    lines = [LineValue(r.account_id, r.debit, r.credit, r.description) for r in rows]
    validate_lines(lines, config.currency_scale)
    await validate_accounts(session, chart.id, lines)
    value = {
        "entry_id": str(locked.id),
        "version": locked.version,
        "accounting_date": locked.accounting_date.isoformat(),
        "lines": [
            {"account_id": str(x.account_id), "debit": str(x.debit), "credit": str(x.credit)}
            for x in lines
        ],
    }
    digest = digest_payload(value)
    prior = await session.scalar(
        select(AccountingPostingRecordModel).where(
            AccountingPostingRecordModel.business_id == locked.business_id,
            AccountingPostingRecordModel.operation_kind == "JOURNAL_POST",
            AccountingPostingRecordModel.idempotency_key == idempotency_key,
        )
    )
    if prior:
        if prior.payload_digest != digest:
            raise HTTPException(409, "Idempotency key was already used with a different payload.")
        return locked, True
    semantic = await session.scalar(
        select(AccountingPostingRecordModel).where(
            AccountingPostingRecordModel.business_id == locked.business_id,
            AccountingPostingRecordModel.source_type == (locked.source_type or "JOURNAL"),
            AccountingPostingRecordModel.source_id == (locked.source_id or str(locked.id)),
            AccountingPostingRecordModel.operation_kind == "JOURNAL_POST",
            AccountingPostingRecordModel.allocation_key == (locked.allocation_key or "primary"),
        )
    )
    if semantic:
        raise HTTPException(409, "A posting already exists for this source identity.")
    now = datetime.now(UTC)
    session.add(
        AccountingPostingRecordModel(
            id=uuid4(),
            business_id=locked.business_id,
            journal_entry_id=locked.id,
            opening_balance_batch_id=None,
            source_type=locked.source_type or "JOURNAL",
            source_id=locked.source_id or str(locked.id),
            operation_kind="JOURNAL_POST",
            allocation_key=locked.allocation_key or "primary",
            idempotency_key=idempotency_key,
            payload_digest=digest,
            posting_method=posting_method,
            posted_by_type=actor_type,
            actor_user_id=actor_id,
            automation_policy_version=policy_version,
            created_at=now,
        )
    )
    audit(
        session,
        actor_id,
        locked.business_id,
        "journal.posted",
        request_id,
        {"journal_entry_id": str(locked.id), "digest": digest},
    )
    outbox(session, locked.business_id, locked.id, "journal.posted")
    await session.flush()
    locked.status = "POSTED"
    locked.posting_method = posting_method
    locked.posted_by_user_id = actor_id
    locked.posted_by_type = actor_type
    locked.automation_policy_version = policy_version
    locked.posted_at = now
    locked.updated_at = now
    locked.version += 1
    await session.flush()
    return locked, False


async def post_auto(
    session: AsyncSession,
    entry: JournalEntryModel,
    request_id: str,
    idempotency_key: str,
    authorization: AutomationPostingAuthorization,
) -> tuple[JournalEntryModel, bool]:
    """Policy-engine entry point; there is intentionally no public AUTO API."""
    if (
        not authorization.authorized
        or not authorization.policy_version
        or entry.source_type != authorization.source_type
        or entry.source_id != authorization.source_id
    ):
        raise HTTPException(403, "Automation policy did not authorize this source for posting.")
    return await post_manual(
        session,
        entry,
        None,
        request_id,
        idempotency_key,
        posting_method="AUTO",
        actor_type="SYSTEM",
        policy_version=authorization.policy_version,
    )
