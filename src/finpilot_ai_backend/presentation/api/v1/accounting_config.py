"""Versioned accounting configuration drafts; no rules are activated before accountant approval."""

import json
from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.domain.permissions import Permission
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingCatalogVersionModel,
    AccountingConfigurationModel,
    BusinessModel,
    SecurityAuditEventModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import (
    BusinessContext,
    business_context,
    require_business_permission,
)

router = APIRouter(prefix="/onboarding/accounting-configuration", tags=["onboarding"])


class AccountingConfigurationDraftRequest(BaseModel):
    expected_version: int = Field(ge=0)
    regime_code: str | None = Field(default=None, min_length=1, max_length=64)
    chart_of_accounts_version_id: UUID | None = None
    report_template_version_id: UUID | None = None
    base_currency: str = Field(default="VND", min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    currency_scale: int = Field(default=0, ge=0, le=6)
    rounding_rule_code: str | None = Field(default=None, min_length=1, max_length=64)
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)
    fiscal_year_start_day: int | None = Field(default=None, ge=1, le=31)
    effective_from: date | None = None

    @model_validator(mode="after")
    def validate_fiscal_start(self):
        if (self.fiscal_year_start_month is None) != (self.fiscal_year_start_day is None):
            raise ValueError("Fiscal-year start month and day must be configured together.")
        if self.fiscal_year_start_month is not None:
            try:
                date(2000, self.fiscal_year_start_month, self.fiscal_year_start_day)
            except ValueError as exc:
                raise ValueError("Fiscal-year start date is invalid.") from exc
        return self


@router.get("")
async def get_accounting_configuration(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    config = await _latest(session, context.business.id)
    if config is None:
        return {
            "business_id": str(context.business.id),
            "version": 0,
            "approval_status": "PENDING_BUSINESS_APPROVAL",
            "base_currency": "VND",
            "pending_fields": [
                "accounting_regime",
                "chart_of_accounts",
                "rounding",
                "fiscal_year",
                "report_templates",
            ],
        }
    return _response(config)


@router.put("")
async def save_accounting_configuration_draft(
    payload: AccountingConfigurationDraftRequest,
    request: Request,
    context: Annotated[
        BusinessContext, Depends(require_business_permission(Permission.CONFIGURE_ACCOUNTING))
    ],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    if payload.base_currency != "VND":
        raise HTTPException(422, "VND is the only supported MVP base currency.")
    await _check_catalog(session, payload.chart_of_accounts_version_id, "CHART_OF_ACCOUNTS")
    await _check_catalog(session, payload.report_template_version_id, "REPORT_TEMPLATES")
    # Serialize config-version creation per tenant before comparing the expected version.
    business = await session.scalar(
        select(BusinessModel).where(BusinessModel.id == context.business.id).with_for_update()
    )
    if business is None:
        raise HTTPException(404, "Business was not found.")
    current = await _latest(session, context.business.id)
    current_version = current.version if current else 0
    if current_version != payload.expected_version:
        raise HTTPException(409, "Accounting configuration version is stale.")
    now = datetime.now(UTC)
    config = AccountingConfigurationModel(
        id=uuid4(),
        business_id=context.business.id,
        version=current_version + 1,
        status="DRAFT",
        approval_status="PENDING_BUSINESS_APPROVAL",
        jurisdiction="VN",
        regime_code=payload.regime_code,
        chart_of_accounts_version_id=payload.chart_of_accounts_version_id,
        report_template_version_id=payload.report_template_version_id,
        base_currency=payload.base_currency,
        currency_scale=payload.currency_scale,
        rounding_rule_code=payload.rounding_rule_code,
        rounding_approval_status="PENDING_BUSINESS_APPROVAL",
        fiscal_year_start_month=payload.fiscal_year_start_month,
        fiscal_year_start_day=payload.fiscal_year_start_day,
        effective_from=payload.effective_from,
        approved_by_user_id=None,
        approved_at=None,
        created_at=now,
    )
    session.add(config)
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="accounting_configuration.draft_saved",
            request_id=request.state.request_id,
            metadata_json=json.dumps({"version": config.version}, separators=(",", ":")),
            created_at=now,
        )
    )
    await session.commit()
    return _response(config)


async def _latest(session: AsyncSession, business_id: UUID) -> AccountingConfigurationModel | None:
    return await session.scalar(
        select(AccountingConfigurationModel)
        .where(AccountingConfigurationModel.business_id == business_id)
        .order_by(AccountingConfigurationModel.version.desc())
        .limit(1)
    )


async def _check_catalog(session: AsyncSession, catalog_id: UUID | None, catalog_type: str) -> None:
    if catalog_id is None:
        return
    catalog = await session.scalar(
        select(AccountingCatalogVersionModel).where(
            AccountingCatalogVersionModel.id == catalog_id,
            AccountingCatalogVersionModel.catalog_type == catalog_type,
            AccountingCatalogVersionModel.jurisdiction == "VN",
        )
    )
    if catalog is None:
        raise HTTPException(422, f"The selected {catalog_type.lower()} version is unsupported.")


def _response(config: AccountingConfigurationModel) -> dict[str, object]:
    pending_fields = []
    if config.regime_code is None:
        pending_fields.append("accounting_regime")
    if config.chart_of_accounts_version_id is None:
        pending_fields.append("chart_of_accounts")
    if config.report_template_version_id is None:
        pending_fields.append("report_templates")
    if config.rounding_rule_code is None:
        pending_fields.append("rounding")
    if config.fiscal_year_start_month is None:
        pending_fields.append("fiscal_year")
    return {
        "business_id": str(config.business_id),
        "configuration_id": str(config.id),
        "version": config.version,
        "status": config.status,
        "approval_status": config.approval_status,
        "jurisdiction": config.jurisdiction,
        "regime_code": config.regime_code,
        "chart_of_accounts_version_id": str(config.chart_of_accounts_version_id)
        if config.chart_of_accounts_version_id
        else None,
        "report_template_version_id": str(config.report_template_version_id)
        if config.report_template_version_id
        else None,
        "base_currency": config.base_currency,
        "currency_scale": config.currency_scale,
        "rounding_rule_code": config.rounding_rule_code,
        "rounding_approval_status": config.rounding_approval_status,
        "fiscal_year_start_month": config.fiscal_year_start_month,
        "fiscal_year_start_day": config.fiscal_year_start_day,
        "effective_from": config.effective_from.isoformat() if config.effective_from else None,
        "pending_fields": pending_fields,
        "usable_for_posting": config.approval_status == "APPROVED" and not pending_fields,
    }
