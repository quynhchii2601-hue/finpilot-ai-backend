"""TOTP enrollment, recovery-code consumption, and session step-up support."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import (
    MFARecoveryCodeModel,
    SecurityAuditEventModel,
    SessionModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import (
    create_recovery_code,
    create_totp_secret,
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    hash_token,
    totp_step_for_code,
)


class MFAError(Exception):
    """MFA state, secret, or code is invalid for the requested operation."""


def begin_enrollment(user: UserModel, settings: Settings) -> str:
    if user.mfa_enabled:
        raise MFAError("MFA is already enabled.")
    if settings.mfa_encryption_key is None:
        raise MFAError("MFA secret encryption is not configured.")
    secret = create_totp_secret()
    user.mfa_secret_encrypted = encrypt_mfa_secret(
        secret.encode("ascii"), settings.mfa_encryption_key.get_secret_value()
    )
    return secret


async def confirm_enrollment(
    session: AsyncSession,
    user: UserModel,
    settings: Settings,
    code: str,
    request_id: str,
) -> list[str]:
    if user.mfa_enabled or user.mfa_secret_encrypted is None:
        raise MFAError("MFA enrollment was not started.")
    secret = _decrypt_secret(user, settings)
    step = totp_step_for_code(secret, code)
    if step is None:
        raise MFAError("MFA code is invalid or expired.")
    activated = await session.execute(
        update(UserModel)
        .where(
            UserModel.id == user.id,
            UserModel.mfa_enabled.is_(False),
            or_(UserModel.mfa_last_used_step.is_(None), UserModel.mfa_last_used_step < step),
        )
        .values(mfa_enabled=True, mfa_last_used_step=step)
        .returning(UserModel.id)
    )
    if activated.scalar_one_or_none() is None:
        raise MFAError("MFA enrollment was already confirmed.")
    user.mfa_enabled = True
    user.mfa_last_used_step = step
    codes = [create_recovery_code() for _ in range(10)]
    now = datetime.now(UTC)
    session.add_all(
        MFARecoveryCodeModel(
            id=uuid4(),
            user_id=user.id,
            code_hash=hash_token(recovery_code),
            consumed_at=None,
            created_at=now,
        )
        for recovery_code in codes
    )
    await session.execute(
        update(SessionModel)
        .where(SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    _audit(session, user.id, "auth.mfa_enabled", request_id)
    return codes


async def verify_and_consume_code(
    session: AsyncSession,
    user: UserModel,
    settings: Settings,
    code: str,
) -> bool:
    if not user.mfa_enabled or user.mfa_secret_encrypted is None:
        return False
    secret = _decrypt_secret(user, settings)
    step = totp_step_for_code(secret, code)
    if step is not None:
        consumed = await session.execute(
            update(UserModel)
            .where(
                UserModel.id == user.id,
                UserModel.mfa_enabled.is_(True),
                or_(
                    UserModel.mfa_last_used_step.is_(None),
                    UserModel.mfa_last_used_step < step,
                ),
            )
            .values(mfa_last_used_step=step)
            .returning(UserModel.id)
        )
        if consumed.scalar_one_or_none() is None:
            return False
        user.mfa_last_used_step = step
        return True
    recovery = await session.scalar(
        select(MFARecoveryCodeModel)
        .where(
            MFARecoveryCodeModel.user_id == user.id,
            MFARecoveryCodeModel.code_hash == hash_token(code),
            MFARecoveryCodeModel.consumed_at.is_(None),
        )
        .with_for_update()
    )
    if recovery is None:
        return False
    now = datetime.now(UTC)
    consumed = await session.execute(
        update(MFARecoveryCodeModel)
        .where(
            MFARecoveryCodeModel.id == recovery.id,
            MFARecoveryCodeModel.consumed_at.is_(None),
        )
        .values(consumed_at=now)
        .returning(MFARecoveryCodeModel.id)
    )
    if consumed.scalar_one_or_none() is None:
        return False
    recovery.consumed_at = now
    return True


async def disable_mfa(session: AsyncSession, user: UserModel, request_id: str) -> None:
    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    user.mfa_last_used_step = None
    await session.execute(
        delete(MFARecoveryCodeModel).where(MFARecoveryCodeModel.user_id == user.id)
    )
    sessions = (
        await session.scalars(
            select(SessionModel).where(
                SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None)
            )
        )
    ).all()
    now = datetime.now(UTC)
    for auth_session in sessions:
        auth_session.revoked_at = now
    _audit(session, user.id, "auth.mfa_disabled", request_id)


async def mark_step_up(
    session: AsyncSession,
    user_id: UUID,
    session_id: UUID,
    request_id: str,
) -> datetime:
    auth_session = await session.scalar(
        select(SessionModel)
        .where(
            SessionModel.id == session_id,
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if auth_session is None:
        raise MFAError("Session is invalid or revoked.")
    now = datetime.now(UTC)
    auth_session.mfa_verified_at = now
    _audit(session, user_id, "auth.mfa_step_up", request_id)
    return now


def _decrypt_secret(user: UserModel, settings: Settings) -> str:
    key = settings.mfa_encryption_key
    if key is None or user.mfa_secret_encrypted is None:
        raise MFAError("MFA secret is not configured.")
    try:
        return decrypt_mfa_secret(user.mfa_secret_encrypted, key.get_secret_value()).decode("ascii")
    except (UnicodeDecodeError, ValueError) as exc:
        raise MFAError("MFA secret cannot be read.") from exc


def _audit(session: AsyncSession, user_id: UUID, event: str, request_id: str) -> None:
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
