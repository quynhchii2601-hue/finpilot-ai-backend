"""Business-scoped automation mode selection with consent and MFA gates."""

import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.domain.permissions import BusinessRole
from finpilot_ai_backend.infrastructure.database.models import (
    AutomationModeHistoryModel,
    AutomationSettingsModel,
    BusinessModel,
    SecurityAuditEventModel,
    SessionModel,
    UserBusinessAccessModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.auth import current_session, current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import BusinessContext, business_context

router = APIRouter(prefix="/automation", tags=["automation"])
FULL_AUTO_CONSENT_VERSION = "full-auto-consent-v1"
STEP_UP_MAX_AGE = timedelta(minutes=5)


class AutomationModeRequest(BaseModel):
    mode: Literal["HUMAN_IN_THE_LOOP", "FULL_AUTO"]
    consent_confirmed: bool = False


@router.get("/settings")
async def get_automation_settings(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    settings = await session.get(AutomationSettingsModel, context.business.id)
    if settings is None:
        raise HTTPException(404, "Automation settings were not found.")
    return _settings_response(settings)


@router.put("/settings")
async def select_automation_mode(
    payload: AutomationModeRequest,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    auth_session: Annotated[SessionModel, Depends(current_session)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    await session.scalar(
        select(BusinessModel).where(BusinessModel.id == context.business.id).with_for_update()
    )
    membership = await session.scalar(
        select(UserBusinessAccessModel)
        .where(
            UserBusinessAccessModel.business_id == context.business.id,
            UserBusinessAccessModel.user_id == user.id,
        )
        .with_for_update()
    )
    if membership is None or membership.role != BusinessRole.OWNER.value:
        raise HTTPException(403, "Only the business owner can select automation mode.")
    now = datetime.now(UTC)
    consent_version: str | None = None
    if payload.mode == "FULL_AUTO":
        if not payload.consent_confirmed:
            raise HTTPException(422, "Explicit FULL_AUTO consent is required.")
        if not user.mfa_enabled or auth_session.mfa_verified_at is None:
            raise HTTPException(403, "MFA step-up is required for FULL_AUTO selection.")
        verified_at = auth_session.mfa_verified_at
        if verified_at.tzinfo is None:
            verified_at = verified_at.replace(tzinfo=UTC)
        if verified_at < now - STEP_UP_MAX_AGE:
            raise HTTPException(403, "MFA step-up has expired.")
        consent_version = FULL_AUTO_CONSENT_VERSION

    settings = await session.scalar(
        select(AutomationSettingsModel)
        .where(AutomationSettingsModel.business_id == context.business.id)
        .with_for_update()
    )
    if settings is None:
        settings = AutomationSettingsModel(
            business_id=context.business.id,
            mode="HUMAN_IN_THE_LOOP",
            auto_post_enabled=False,
            consented_by_user_id=None,
            consented_at=None,
            consent_version=None,
            updated_at=now,
        )
        session.add(settings)
    previous_mode = settings.mode
    settings.mode = payload.mode
    settings.auto_post_enabled = False
    settings.consented_by_user_id = user.id if consent_version else None
    settings.consented_at = now if consent_version else None
    settings.consent_version = consent_version
    settings.updated_at = now
    session.add(
        AutomationModeHistoryModel(
            id=uuid4(),
            business_id=context.business.id,
            user_id=user.id,
            previous_mode=previous_mode,
            new_mode=payload.mode,
            consent_version=consent_version,
            changed_at=now,
        )
    )
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="automation.mode_selected",
            request_id=request.state.request_id,
            metadata_json=json.dumps(
                {"mode": payload.mode, "consent_version": consent_version},
                separators=(",", ":"),
            ),
            created_at=now,
        )
    )
    await session.commit()
    response = _settings_response(settings)
    response["capability_status"] = (
        "pending_policy" if payload.mode == "FULL_AUTO" else "manual_only"
    )
    return response


def _settings_response(settings: AutomationSettingsModel) -> dict[str, object]:
    return {
        "mode": settings.mode,
        "auto_post_enabled": settings.auto_post_enabled,
        "consented_by_user_id": (
            str(settings.consented_by_user_id) if settings.consented_by_user_id else None
        ),
        "consented_at": settings.consented_at.isoformat() if settings.consented_at else None,
        "consent_version": settings.consent_version,
        "updated_at": settings.updated_at.isoformat(),
    }
