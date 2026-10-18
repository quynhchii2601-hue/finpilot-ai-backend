"""Business-scoped onboarding progress and resumable drafts."""

import json
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.domain.permissions import BusinessRole, Permission, has_permission
from finpilot_ai_backend.infrastructure.database.models import (
    OnboardingProgressModel,
    SecurityAuditEventModel,
    UserModel,
)
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import BusinessContext, business_context

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


class OnboardingDraftRequest(BaseModel):
    step: Literal[
        "business_profile", "accounting_configuration", "opening_balances", "automation_mode"
    ]
    data: dict[str, object]
    expected_version: int = Field(ge=0)


@router.get("/status")
async def get_onboarding_status(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    progress = await session.get(OnboardingProgressModel, context.business.id)
    if progress is None:
        raise HTTPException(404, "Onboarding progress was not found.")
    return {
        "business_id": str(context.business.id),
        "status": progress.status,
        "current_step": progress.current_step,
        "draft": json.loads(progress.draft_json),
        "version": progress.version,
        "updated_at": progress.updated_at.isoformat(),
    }


@router.put("/draft")
async def save_onboarding_draft(
    payload: OnboardingDraftRequest,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    role = context.membership.role
    if payload.step in {"business_profile", "automation_mode"}:
        allowed = role == BusinessRole.OWNER.value
    else:
        allowed = has_permission(role, Permission.CONFIGURE_ACCOUNTING)
    if not allowed:
        raise HTTPException(403, "This role cannot edit the requested onboarding step.")
    _reject_secret_fields(payload.data)
    try:
        encoded = json.dumps(
            payload.data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
    except (TypeError, ValueError, RecursionError) as exc:
        raise HTTPException(422, "Onboarding draft must contain JSON values only.") from exc
    if len(encoded.encode("utf-8")) > 64 * 1024:
        raise HTTPException(413, "Onboarding draft exceeds 64 KiB.")

    progress = await session.scalar(
        select(OnboardingProgressModel)
        .where(OnboardingProgressModel.business_id == context.business.id)
        .with_for_update()
    )
    if progress is None:
        raise HTTPException(404, "Onboarding progress was not found.")
    if progress.version != payload.expected_version:
        raise HTTPException(409, "Onboarding draft version is stale.")
    draft = json.loads(progress.draft_json)
    draft[payload.step] = payload.data
    progress.current_step = payload.step
    progress.draft_json = json.dumps(draft, ensure_ascii=False, separators=(",", ":"))
    progress.status = "in_progress"
    progress.updated_at = datetime.now(UTC)
    progress.version += 1
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user.id,
            business_id=context.business.id,
            event_type="onboarding.draft_saved",
            request_id=request.state.request_id,
            metadata_json=json.dumps({"step": payload.step}, separators=(",", ":")),
            created_at=progress.updated_at,
        )
    )
    await session.commit()
    return {
        "business_id": str(context.business.id),
        "current_step": progress.current_step,
        "status": progress.status,
        "draft": draft,
        "version": progress.version,
        "updated_at": progress.updated_at.isoformat(),
    }


def _reject_secret_fields(value: object) -> None:
    forbidden_markers = (
        "password",
        "token",
        "secret",
        "privatekey",
        "apikey",
        "credential",
    )
    if isinstance(value, dict):
        for key, child in value.items():
            normalized_key = "".join(
                character for character in key.casefold() if character.isalnum()
            )
            if any(marker in normalized_key for marker in forbidden_markers):
                raise HTTPException(422, "Secrets cannot be stored in onboarding drafts.")
            _reject_secret_fields(child)
    elif isinstance(value, list):
        for child in value:
            _reject_secret_fields(child)
