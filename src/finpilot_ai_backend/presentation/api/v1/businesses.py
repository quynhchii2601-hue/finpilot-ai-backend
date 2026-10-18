"""Business membership APIs scoped by a server-verified membership header."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application.auth import normalize_email
from finpilot_ai_backend.bootstrap import Container
from finpilot_ai_backend.domain.permissions import BusinessRole, Permission, has_permission
from finpilot_ai_backend.infrastructure.database.models import (
    AutomationSettingsModel,
    BusinessInvitationModel,
    BusinessModel,
    OnboardingProgressModel,
    SecurityAuditEventModel,
    UserBusinessAccessModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import create_opaque_token, hash_token
from finpilot_ai_backend.presentation.api.dependencies import get_container
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session

router = APIRouter(prefix="/businesses", tags=["businesses"])
invitation_router = APIRouter(prefix="/business-invitations", tags=["business-invitations"])


@dataclass(frozen=True, slots=True)
class BusinessContext:
    business: BusinessModel
    membership: UserBusinessAccessModel


class CreateBusinessRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    legal_name: str | None = Field(default=None, max_length=300)
    tax_id: str | None = Field(default=None, max_length=64)
    timezone: str = Field(min_length=1, max_length=64)
    currency: str = Field(min_length=3, max_length=3, pattern="^[A-Z]{3}$")

    @field_validator("name")
    @classmethod
    def normalize_business_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Business name must not be blank.")
        return normalized


class UpdateBusinessRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    legal_name: str | None = Field(default=None, max_length=300)
    tax_id: str | None = Field(default=None, max_length=64)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern="^[A-Z]{3}$")

    @field_validator("name")
    @classmethod
    def normalize_business_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Business name must not be blank.")
        return normalized


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: BusinessRole


class ChangeMemberRoleRequest(BaseModel):
    role: BusinessRole


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)


async def business_context(
    business_id: Annotated[UUID, Header(alias="X-Business-ID")],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BusinessContext:
    membership = await session.scalar(
        select(UserBusinessAccessModel).where(
            UserBusinessAccessModel.user_id == user.id,
            UserBusinessAccessModel.business_id == business_id,
        )
    )
    if membership is None:
        raise HTTPException(404, "Business was not found.")
    business = await session.get(BusinessModel, business_id)
    if business is None:
        raise HTTPException(404, "Business was not found.")
    return BusinessContext(business, membership)


def require_role(context: BusinessContext, permission: Permission) -> None:
    if not has_permission(context.membership.role, permission):
        raise HTTPException(403, "Insufficient business permission.")


def require_business_permission(permission: Permission):
    """Reusable FastAPI dependency for business-scoped module permissions."""

    async def dependency(
        context: Annotated[BusinessContext, Depends(business_context)],
    ) -> BusinessContext:
        require_role(context, permission)
        return context

    return dependency


@router.post("", status_code=201)
async def create_business(
    payload: CreateBusinessRequest,
    request: Request,
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    if user.email_verified_at is None:
        raise HTTPException(403, "Verify your email before creating a business.")
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(422, "Unknown timezone.") from exc
    now = datetime.now(UTC)
    business = BusinessModel(
        id=uuid4(),
        name=payload.name.strip(),
        legal_name=payload.legal_name,
        tax_id=payload.tax_id,
        timezone=payload.timezone,
        currency=payload.currency,
        created_at=now,
        updated_at=now,
    )
    session.add(business)
    await session.flush()
    session.add(
        UserBusinessAccessModel(
            id=uuid4(),
            user_id=user.id,
            business_id=business.id,
            role=BusinessRole.OWNER.value,
            created_at=now,
        )
    )
    session.add(
        OnboardingProgressModel(
            business_id=business.id,
            current_step="business_profile",
            status="in_progress",
            draft_json="{}",
            updated_at=now,
        )
    )
    session.add(
        AutomationSettingsModel(
            business_id=business.id,
            mode="HUMAN_IN_THE_LOOP",
            auto_post_enabled=False,
            consented_by_user_id=None,
            consented_at=None,
            consent_version=None,
            updated_at=now,
        )
    )
    await _audit(session, user.id, business.id, "business.created", request.state.request_id)
    await session.commit()
    return {"business_id": str(business.id), "role": BusinessRole.OWNER.value}


@router.get("/current")
async def get_current_business(
    context: Annotated[BusinessContext, Depends(business_context)],
) -> dict[str, str | None]:
    return {
        "id": str(context.business.id),
        "name": context.business.name,
        "legal_name": context.business.legal_name,
        "tax_id": context.business.tax_id,
        "timezone": context.business.timezone,
        "currency": context.business.currency,
        "role": context.membership.role,
    }


@router.patch("/current")
async def update_current_business(
    payload: UpdateBusinessRequest,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str | None]:
    if context.membership.role != BusinessRole.OWNER.value:
        raise HTTPException(403, "Only the business owner can update its profile.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "At least one business field must be provided.")
    if any(
        field in changes and changes[field] is None for field in ("name", "timezone", "currency")
    ):
        raise HTTPException(422, "Name, timezone, and currency cannot be null.")
    if "timezone" in changes:
        try:
            ZoneInfo(changes["timezone"])
        except ZoneInfoNotFoundError as exc:
            raise HTTPException(422, "Unknown timezone.") from exc
    await session.scalar(
        select(BusinessModel).where(BusinessModel.id == context.business.id).with_for_update()
    )
    actor = await _lock_owner_membership(session, context.business.id, user.id)
    if actor is None:
        raise HTTPException(403, "Only the business owner can update its profile.")
    for field, value in changes.items():
        setattr(context.business, field, value)
    context.business.updated_at = datetime.now(UTC)
    await _audit(
        session,
        user.id,
        context.business.id,
        "business.profile_updated",
        request.state.request_id,
        {"fields": ",".join(sorted(changes))},
    )
    await session.commit()
    return {
        "id": str(context.business.id),
        "name": context.business.name,
        "legal_name": context.business.legal_name,
        "tax_id": context.business.tax_id,
        "timezone": context.business.timezone,
        "currency": context.business.currency,
        "role": actor.role,
    }


@router.get("/current/members")
async def list_members(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[dict[str, str]]:
    require_role(context, Permission.MANAGE_MEMBERS)
    rows = await session.execute(
        select(UserModel.id, UserModel.email, UserBusinessAccessModel.role)
        .join(UserBusinessAccessModel, UserBusinessAccessModel.user_id == UserModel.id)
        .where(UserBusinessAccessModel.business_id == context.business.id)
        .order_by(UserModel.email_normalized)
    )
    return [
        {"user_id": str(user_id), "email": email, "role": role}
        for user_id, email, role in rows.all()
    ]


@router.post("/current/member-invitations", status_code=202)
async def invite_member(
    payload: InviteMemberRequest,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await _lock_business(context.business.id, session)
    await _require_current_owner(session, context.business.id, user.id)
    email = normalize_email(str(payload.email))
    existing = await session.scalar(
        select(UserBusinessAccessModel.id)
        .join(UserModel, UserModel.id == UserBusinessAccessModel.user_id)
        .where(
            UserBusinessAccessModel.business_id == context.business.id,
            UserModel.email_normalized == email,
        )
    )
    if existing is not None:
        raise HTTPException(409, "This email already has business access.")
    token = create_opaque_token()
    now = datetime.now(UTC)
    pending = await session.scalar(
        select(BusinessInvitationModel.id).where(
            BusinessInvitationModel.business_id == context.business.id,
            BusinessInvitationModel.email_normalized == email,
            BusinessInvitationModel.accepted_at.is_(None),
            BusinessInvitationModel.revoked_at.is_(None),
            BusinessInvitationModel.expires_at > now,
        )
    )
    if pending is not None:
        raise HTTPException(409, "A pending invitation already exists for this email.")
    invitation = BusinessInvitationModel(
        id=uuid4(),
        business_id=context.business.id,
        email_normalized=email,
        role=payload.role.value,
        token_hash=hash_token(token),
        invited_by_user_id=user.id,
        accepted_by_user_id=None,
        created_at=now,
        expires_at=now + timedelta(days=7),
        accepted_at=None,
        revoked_at=None,
    )
    session.add(invitation)
    _enqueue_invitation_email(
        session,
        container,
        user,
        str(payload.email),
        token,
        context.business.name,
        payload.role.value,
    )
    await _audit(
        session,
        user.id,
        context.business.id,
        "business.invitation_created",
        request.state.request_id,
    )
    await session.commit()
    return {"invitation_id": str(invitation.id), "status": "pending"}


@router.patch("/current/members/{member_user_id}")
async def change_member_role(
    member_user_id: UUID,
    payload: ChangeMemberRoleRequest,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await _lock_business(context.business.id, session)
    await _require_current_owner(session, context.business.id, user.id)
    membership = await session.scalar(
        select(UserBusinessAccessModel).where(
            UserBusinessAccessModel.business_id == context.business.id,
            UserBusinessAccessModel.user_id == member_user_id,
        )
    )
    if membership is None:
        raise HTTPException(404, "Member was not found.")
    if membership.role == BusinessRole.OWNER.value and payload.role != BusinessRole.OWNER:
        await _ensure_another_owner(session, context.business.id, membership.id)
    membership.role = payload.role.value
    await _audit(
        session,
        user.id,
        context.business.id,
        "business.member_role_changed",
        request.state.request_id,
        {"target_user_id": str(member_user_id), "role": payload.role.value},
    )
    await session.commit()
    return {"user_id": str(member_user_id), "role": membership.role}


@router.delete("/current/members/{member_user_id}", status_code=204)
async def revoke_member(
    member_user_id: UUID,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    await _lock_business(context.business.id, session)
    await _require_current_owner(session, context.business.id, user.id)
    membership = await session.scalar(
        select(UserBusinessAccessModel).where(
            UserBusinessAccessModel.business_id == context.business.id,
            UserBusinessAccessModel.user_id == member_user_id,
        )
    )
    if membership is None:
        raise HTTPException(404, "Member was not found.")
    if membership.role == BusinessRole.OWNER.value:
        await _ensure_another_owner(session, context.business.id, membership.id)
    member = await session.get(UserModel, member_user_id)
    if member is not None:
        await session.execute(
            update(BusinessInvitationModel)
            .where(
                BusinessInvitationModel.business_id == context.business.id,
                BusinessInvitationModel.email_normalized == member.email_normalized,
                BusinessInvitationModel.accepted_at.is_(None),
                BusinessInvitationModel.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
    await session.delete(membership)
    await _audit(
        session,
        user.id,
        context.business.id,
        "business.member_revoked",
        request.state.request_id,
        {"target_user_id": str(member_user_id)},
    )
    await session.commit()
    return Response(status_code=204)


@invitation_router.post("/accept", status_code=201)
async def accept_invitation(
    payload: AcceptInvitationRequest,
    request: Request,
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    if user.email_verified_at is None:
        raise HTTPException(403, "Verify your email before accepting an invitation.")
    invitation_hint = await session.scalar(
        select(BusinessInvitationModel).where(
            BusinessInvitationModel.token_hash == hash_token(payload.token)
        )
    )
    if invitation_hint is None:
        raise HTTPException(400, "Invitation is invalid or expired.")
    await _lock_business(invitation_hint.business_id, session)
    invitation = await session.scalar(
        select(BusinessInvitationModel)
        .where(BusinessInvitationModel.token_hash == hash_token(payload.token))
        .with_for_update()
    )
    now = datetime.now(UTC)
    if (
        invitation is None
        or invitation.accepted_at is not None
        or invitation.revoked_at is not None
        or invitation.expires_at.replace(tzinfo=UTC) <= now
        or invitation.email_normalized != user.email_normalized
    ):
        raise HTTPException(400, "Invitation is invalid or expired.")
    exists = await session.scalar(
        select(UserBusinessAccessModel.id).where(
            UserBusinessAccessModel.user_id == user.id,
            UserBusinessAccessModel.business_id == invitation.business_id,
        )
    )
    if exists is not None:
        raise HTTPException(409, "Account already belongs to this business.")
    session.add(
        UserBusinessAccessModel(
            id=uuid4(),
            user_id=user.id,
            business_id=invitation.business_id,
            role=invitation.role,
            created_at=now,
        )
    )
    invitation.accepted_by_user_id = user.id
    invitation.accepted_at = now
    await session.execute(
        update(BusinessInvitationModel)
        .where(
            BusinessInvitationModel.business_id == invitation.business_id,
            BusinessInvitationModel.email_normalized == user.email_normalized,
            BusinessInvitationModel.id != invitation.id,
            BusinessInvitationModel.accepted_at.is_(None),
            BusinessInvitationModel.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await _audit(
        session,
        user.id,
        invitation.business_id,
        "business.invitation_accepted",
        request.state.request_id,
    )
    await session.commit()
    return {"business_id": str(invitation.business_id), "role": invitation.role}


@invitation_router.delete("/{invitation_id}", status_code=204)
async def revoke_invitation(
    invitation_id: UUID,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    await _lock_business(context.business.id, session)
    await _require_current_owner(session, context.business.id, user.id)
    invitation = await session.scalar(
        select(BusinessInvitationModel)
        .where(
            BusinessInvitationModel.id == invitation_id,
            BusinessInvitationModel.business_id == context.business.id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise HTTPException(404, "Invitation was not found.")
    if invitation.accepted_at is not None:
        raise HTTPException(409, "An accepted invitation cannot be revoked.")
    if invitation.revoked_at is None:
        invitation.revoked_at = datetime.now(UTC)
        await _audit(
            session,
            user.id,
            context.business.id,
            "business.invitation_revoked",
            request.state.request_id,
            {"invitation_id": str(invitation.id)},
        )
        await session.commit()
    return Response(status_code=204)


async def _ensure_another_owner(
    session: AsyncSession, business_id: UUID, excluded_membership_id: UUID
) -> None:
    count = await session.scalar(
        select(func.count())
        .select_from(UserBusinessAccessModel)
        .where(
            UserBusinessAccessModel.business_id == business_id,
            UserBusinessAccessModel.role == BusinessRole.OWNER.value,
            UserBusinessAccessModel.id != excluded_membership_id,
        )
    )
    if not count:
        raise HTTPException(409, "A business must retain at least one owner.")


async def _lock_business(business_id: UUID, session: AsyncSession) -> None:
    await session.scalar(
        select(BusinessModel).where(BusinessModel.id == business_id).with_for_update()
    )


async def _lock_owner_membership(
    session: AsyncSession, business_id: UUID, user_id: UUID
) -> UserBusinessAccessModel | None:
    membership = await session.scalar(
        select(UserBusinessAccessModel)
        .where(
            UserBusinessAccessModel.business_id == business_id,
            UserBusinessAccessModel.user_id == user_id,
        )
        .with_for_update()
    )
    if membership is None or membership.role != BusinessRole.OWNER.value:
        return None
    return membership


async def _require_current_owner(session: AsyncSession, business_id: UUID, user_id: UUID) -> None:
    if await _lock_owner_membership(session, business_id, user_id) is None:
        raise HTTPException(403, "Only the business owner can manage members.")


async def _audit(
    session: AsyncSession,
    user_id: UUID,
    business_id: UUID,
    event: str,
    request_id: str,
    metadata: dict[str, str] | None = None,
) -> None:
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user_id,
            business_id=business_id,
            event_type=event,
            request_id=request_id,
            metadata_json=json.dumps(metadata or {}, separators=(",", ":")),
            created_at=datetime.now(UTC),
        )
    )


def _enqueue_invitation_email(
    session: AsyncSession,
    container: Container,
    inviter: UserModel,
    recipient: str,
    token: str,
    business_name: str,
    role: str,
) -> None:
    key = container.settings.email_outbox_encryption_key
    if key is None:
        raise HTTPException(503, "Email outbox is not configured.")
    from finpilot_ai_backend.infrastructure.database.models import EmailOutboxModel
    from finpilot_ai_backend.infrastructure.security import encrypt_outbox_payload

    session.add(
        EmailOutboxModel(
            id=uuid4(),
            user_id=inviter.id,
            template="business_invitation",
            recipient_email=recipient,
            payload_encrypted=encrypt_outbox_payload(
                {"token": token, "business_name": business_name, "role": role},
                key.get_secret_value(),
            ),
            created_at=datetime.now(UTC),
            sent_at=None,
        )
    )
