"""Authentication API contracts for JWT access and rotating refresh tokens."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import quote
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application import mfa as mfa_service
from finpilot_ai_backend.application.auth import AuthenticationError, AuthService, RateLimited
from finpilot_ai_backend.application.mfa import MFAError
from finpilot_ai_backend.bootstrap import Container
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import (
    SecurityAuditEventModel,
    SessionModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import (
    create_csrf_token,
    decode_access_token,
    verify_csrf_token,
    verify_password,
)
from finpilot_ai_backend.presentation.api.dependencies import get_container

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=1024)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)
    mfa_code: str | None = Field(default=None, min_length=6, max_length=64)


class MFAConfirmRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern="^[0-9]{6}$")


class MFADisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=1024)
    code: str = Field(min_length=6, max_length=64)


class RefreshRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=32, max_length=256)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=32, max_length=256)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=12, max_length=1024)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str


async def get_session(
    container: Annotated[Container, Depends(get_container)],
) -> AsyncIterator[AsyncSession]:
    async with container.sessions() as session:
        yield session


def _service(session: AsyncSession, settings: Settings) -> AuthService:
    return AuthService(session, settings)


@router.post("/register", status_code=201)
async def register(
    payload: RegisterRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    try:
        await _service(session, container.settings).register(
            str(payload.email), payload.password, request.state.request_id
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"status": "Registration request received."}


@router.post("/login", response_model=TokenResponse, response_model_exclude_none=True)
async def login(
    payload: LoginRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
    response: Response,
) -> TokenResponse:
    try:
        tokens = await _service(session, container.settings).login(
            str(payload.email),
            payload.password,
            request.state.request_id,
            request.client.host if request.client else "unknown",
            payload.mfa_code,
        )
    except RateLimited as exc:
        raise HTTPException(429, "Too many authentication attempts. Try again later.") from exc
    except AuthenticationError as exc:
        raise HTTPException(401, "Invalid credentials or account requires verification.") from exc
    except RuntimeError as exc:
        raise HTTPException(503, "Authentication is not configured.") from exc
    _set_auth_cookies(response, tokens.refresh_token, container.settings)
    return _token_response(tokens, container.settings)


@router.post("/verify-email", status_code=204)
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    try:
        await _service(session, container.settings).verify_email(
            payload.token, request.state.request_id
        )
    except AuthenticationError as exc:
        raise HTTPException(400, "Verification token is invalid or expired.") from exc
    return Response(status_code=204)


async def current_session(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SessionModel:
    if credentials is None or container.settings.jwt_public_key is None:
        raise HTTPException(401, "Authentication required.")
    try:
        claims = decode_access_token(
            credentials.credentials,
            container.settings.jwt_public_key.get_secret_value(),
            container.settings.jwt_issuer,
            container.settings.jwt_audience,
            verification_keys=_verification_keyring(container.settings),
        )
        user_id = UUID(str(claims["sub"]))
        session_id = UUID(str(claims["sid"]))
    except (ValueError, KeyError, TypeError, jwt.PyJWTError) as exc:
        raise HTTPException(401, "Invalid access token.") from exc
    row = await session.scalar(
        select(SessionModel).where(
            SessionModel.id == session_id,
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
            SessionModel.expires_at > datetime.now(UTC),
        )
    )
    if row is None:
        raise HTTPException(401, "Session is revoked or expired.")
    return row


async def current_user(
    auth_session: Annotated[SessionModel, Depends(current_session)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserModel:
    user = await session.get(UserModel, auth_session.user_id)
    if user is None:
        raise HTTPException(401, "Session is revoked or expired.")
    return user


@router.post("/mfa/enroll")
async def enroll_mfa(
    request: Request,
    user: Annotated[UserModel, Depends(current_user)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    locked_user = await session.scalar(
        select(UserModel).where(UserModel.id == user.id).with_for_update()
    )
    try:
        secret = mfa_service.begin_enrollment(locked_user, container.settings)
    except MFAError as exc:
        raise HTTPException(409, str(exc)) from exc
    _audit_mfa(session, user.id, "auth.mfa_enrollment_started", request.state.request_id)
    await session.commit()
    label = quote(f"FinPilot AI:{user.email}", safe="")
    provisioning_uri = f"otpauth://totp/{label}?secret={secret}&issuer=FinPilot%20AI&algorithm=SHA1&digits=6&period=30"
    return {"secret": secret, "provisioning_uri": provisioning_uri}


@router.post("/mfa/confirm")
async def confirm_mfa_enrollment(
    payload: MFAConfirmRequest,
    request: Request,
    user: Annotated[UserModel, Depends(current_user)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, list[str]]:
    await _require_mfa_rate_limit(session, container, user, request)
    locked_user = await session.scalar(
        select(UserModel).where(UserModel.id == user.id).with_for_update()
    )
    try:
        codes = await mfa_service.confirm_enrollment(
            session, locked_user, container.settings, payload.code, request.state.request_id
        )
    except MFAError as exc:
        raise HTTPException(400, "MFA enrollment code is invalid or expired.") from exc
    await session.commit()
    return {"recovery_codes": codes}


@router.post("/mfa/disable", status_code=204)
async def disable_mfa(
    payload: MFADisableRequest,
    request: Request,
    user: Annotated[UserModel, Depends(current_user)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    await _require_mfa_rate_limit(session, container, user, request)
    locked_user = await session.scalar(
        select(UserModel).where(UserModel.id == user.id).with_for_update()
    )
    if not verify_password(
        locked_user.password_hash, payload.password
    ) or not await mfa_service.verify_and_consume_code(
        session, locked_user, container.settings, payload.code
    ):
        raise HTTPException(401, "Password or MFA code is invalid.")
    await mfa_service.disable_mfa(session, locked_user, request.state.request_id)
    await session.commit()
    return Response(status_code=204)


@router.post("/mfa/step-up")
async def mfa_step_up(
    payload: MFAConfirmRequest,
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    user: Annotated[UserModel, Depends(current_user)],
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str | int]:
    if not user.mfa_enabled or credentials is None or container.settings.jwt_public_key is None:
        raise HTTPException(403, "MFA enrollment is required for step-up authentication.")
    await _require_mfa_rate_limit(session, container, user, request)
    claims = decode_access_token(
        credentials.credentials,
        container.settings.jwt_public_key.get_secret_value(),
        container.settings.jwt_issuer,
        container.settings.jwt_audience,
        verification_keys=_verification_keyring(container.settings),
    )
    session_id = UUID(str(claims["sid"]))
    locked_user = await session.scalar(
        select(UserModel).where(UserModel.id == user.id).with_for_update()
    )
    if not await mfa_service.verify_and_consume_code(
        session, locked_user, container.settings, payload.code
    ):
        raise HTTPException(401, "MFA code is invalid or already used.")
    verified_at = await mfa_service.mark_step_up(
        session, user.id, session_id, request.state.request_id
    )
    await session.commit()
    return {"verified_at": verified_at.isoformat(), "valid_for_seconds": 300}


@router.post("/resend-verification", status_code=202)
async def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await _service(session, container.settings).resend_verification(
        str(payload.email),
        request.state.request_id,
        request.client.host if request.client else "unknown",
    )
    return {"status": "If the account requires verification, an email will be sent."}


@router.post("/forgot-password", status_code=202)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    await _service(session, container.settings).request_password_reset(
        str(payload.email),
        request.state.request_id,
        request.client.host if request.client else "unknown",
    )
    return {"status": "If the account exists, password reset instructions will be sent."}


@router.post("/reset-password", status_code=204)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    try:
        await _service(session, container.settings).reset_password(
            payload.token, payload.new_password, request.state.request_id
        )
    except AuthenticationError as exc:
        raise HTTPException(400, "Password reset token is invalid or expired.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(status_code=204)


@router.post("/refresh", response_model=TokenResponse, response_model_exclude_none=True)
async def refresh(
    payload: RefreshRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
    response: Response,
    refresh_cookie: Annotated[str | None, Cookie(alias="refresh_token")] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias="csrf_token")] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> TokenResponse:
    if container.settings.environment == "production":
        if not verify_csrf_token(csrf_cookie, csrf_header, _csrf_secret(container.settings)):
            raise HTTPException(403, "CSRF validation failed.")
        refresh_token = refresh_cookie
    else:
        refresh_token = payload.refresh_token or refresh_cookie
    if refresh_token is None:
        raise HTTPException(401, "Refresh token is invalid or expired.")
    try:
        tokens = await _service(session, container.settings).refresh(
            refresh_token, request.state.request_id
        )
    except AuthenticationError as exc:
        raise HTTPException(401, "Refresh token is invalid or expired.") from exc
    except RuntimeError as exc:
        raise HTTPException(503, "Authentication is not configured.") from exc
    _set_auth_cookies(response, tokens.refresh_token, container.settings)
    return _token_response(tokens, container.settings)


@router.post("/logout", status_code=204)
async def logout(
    payload: LogoutRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_session)],
    response: Response,
    refresh_cookie: Annotated[str | None, Cookie(alias="refresh_token")] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias="csrf_token")] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> Response:
    if container.settings.environment == "production":
        if not verify_csrf_token(csrf_cookie, csrf_header, _csrf_secret(container.settings)):
            raise HTTPException(403, "CSRF validation failed.")
        refresh_token = refresh_cookie
    else:
        refresh_token = payload.refresh_token or refresh_cookie
    if refresh_token is not None:
        await _service(session, container.settings).logout(refresh_token, request.state.request_id)
    _clear_auth_cookies(response, container.settings)
    response.status_code = 204
    response.body = b""
    return response


def _audit_mfa(session: AsyncSession, user_id: UUID, event: str, request_id: str) -> None:
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user_id,
            business_id=None,
            event_type=event,
            request_id=request_id,
            metadata_json="{}",
            created_at=datetime.now(UTC),
        )
    )


def _verification_keyring(settings: Settings) -> dict[str, str]:
    keys = {
        key_id: key.get_secret_value() for key_id, key in settings.jwt_verification_keys.items()
    }
    if settings.jwt_public_key is not None:
        keys[settings.jwt_key_id] = settings.jwt_public_key.get_secret_value()
    return keys


def _csrf_secret(settings: Settings) -> str:
    return (
        settings.csrf_secret_key.get_secret_value()
        if settings.csrf_secret_key is not None
        else "local-only-csrf-secret-key-not-for-production"
    )


def _set_auth_cookies(response: Response, refresh_token: str, settings: Settings) -> None:
    secure = settings.environment == "production"
    max_age = settings.refresh_token_days * 24 * 60 * 60
    common = {"secure": secure, "samesite": "strict", "path": "/api/v1/auth", "max_age": max_age}
    response.set_cookie("refresh_token", refresh_token, httponly=True, **common)
    response.set_cookie(
        "csrf_token", create_csrf_token(_csrf_secret(settings)), httponly=False, **common
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    secure = settings.environment == "production"
    common = {"secure": secure, "samesite": "strict", "path": "/api/v1/auth"}
    response.delete_cookie("refresh_token", httponly=True, **common)
    response.delete_cookie("csrf_token", httponly=False, **common)


def _token_response(tokens, settings: Settings) -> TokenResponse:
    # Production browser clients only receive the short-lived access token in JSON.
    return TokenResponse(
        access_token=tokens.access_token,
        refresh_token=(None if settings.environment == "production" else tokens.refresh_token),
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


async def _require_mfa_rate_limit(
    session: AsyncSession, container: Container, user: UserModel, request: Request
) -> None:
    allowed = await _service(session, container.settings).reserve_mfa_request(
        user.email_normalized, request.client.host if request.client else "unknown"
    )
    if not allowed:
        raise HTTPException(429, "Too many MFA attempts. Try again later.")


@router.get("/me", response_model=UserResponse)
async def me(user: Annotated[UserModel, Depends(current_user)]) -> UserModel:
    return user
