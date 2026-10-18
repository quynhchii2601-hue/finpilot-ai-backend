"""Account registration and JWT/refresh-session lifecycle."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application.mfa import verify_and_consume_code
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import (
    AuthRateLimitModel,
    EmailOutboxModel,
    OneTimeTokenModel,
    SecurityAuditEventModel,
    SessionModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import (
    PASSWORD_HASHER,
    create_access_token,
    create_opaque_token,
    encrypt_outbox_payload,
    hash_password,
    hash_token,
    verify_password,
)

_DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash("finpilot-dummy-password-never-used")


class AuthenticationError(Exception):
    """Generic authentication failure; callers must not reveal account state."""


class RateLimited(Exception):
    """Authentication attempts exceeded the configured shared limit."""


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def register(self, email: str, password: str, request_id: str) -> UUID:
        normalized = normalize_email(email)
        existing = await self._session.scalar(
            select(UserModel.id).where(UserModel.email_normalized == normalized)
        )
        if existing is not None:
            PASSWORD_HASHER.hash("finpilot-registration-dummy-password")
            await self._audit(existing, "auth.register_duplicate", request_id)
            await self._session.commit()
            return existing
        now = datetime.now(UTC)
        user = UserModel(
            id=uuid4(),
            email=email.strip(),
            email_normalized=normalized,
            password_hash=hash_password(password),
            email_verified_at=None,
            mfa_secret_encrypted=None,
            mfa_enabled=False,
            created_at=now,
            updated_at=now,
        )
        self._session.add(user)
        await self._session.flush()
        token = await self._create_one_time_token(user, "email_verification")
        self._enqueue_email(user, "verify_email", token)
        await self._audit(user.id, "auth.register", request_id)
        await self._session.commit()
        return user.id

    async def login(
        self,
        email: str,
        password: str,
        request_id: str,
        client_ip: str,
        mfa_code: str | None = None,
    ) -> TokenPair:
        normalized_email = normalize_email(email)
        keys = self._rate_keys("login", normalized_email, client_ip)
        now = datetime.now(UTC)
        await self._cleanup_rate_limits(now)
        is_limited = False
        reserved_keys: list[bytes] = []
        for key in keys:
            count = await self._reserve_login_attempt(key, now)
            if count > self._settings.login_rate_limit_attempts:
                is_limited = True
            else:
                reserved_keys.append(key)
        if is_limited:
            for key in reserved_keys:
                await self._finish_login_attempt(key, now, failed=False, release_reservation=True)
            await self._session.commit()
            raise RateLimited
        user = await self._session.scalar(
            select(UserModel)
            .where(UserModel.email_normalized == normalized_email)
            .with_for_update()
        )
        valid_password = verify_password(
            user.password_hash if user is not None else _DUMMY_PASSWORD_HASH, password
        )
        valid_mfa = True
        if user is not None and user.mfa_enabled and valid_password and user.email_verified_at:
            valid_mfa = mfa_code is not None and await verify_and_consume_code(
                self._session, user, self._settings, mfa_code
            )
        elif mfa_code is not None:
            valid_mfa = False
        if user is None or not valid_password or not valid_mfa:
            await self._audit(
                None if user is None else user.id,
                "auth.login_failed",
                request_id,
            )
            for key in keys:
                await self._finish_login_attempt(key, now, failed=True)
            await self._session.commit()
            raise AuthenticationError
        if not user.email_verified_at:
            await self._audit(user.id, "auth.login_unverified", request_id)
            for key in keys:
                await self._finish_login_attempt(key, now, failed=True)
            await self._session.commit()
            raise AuthenticationError

        for key in keys:
            await self._finish_login_attempt(key, now, failed=False)

        now = datetime.now(UTC)
        refresh = create_opaque_token()
        session_id = uuid4()
        session_row = SessionModel(
            id=session_id,
            user_id=user.id,
            token_hash=hash_token(refresh),
            refresh_family_id=session_id,
            expires_at=now + timedelta(days=self._settings.refresh_token_days),
            revoked_at=None,
            replaced_by_id=None,
            mfa_verified_at=now if user.mfa_enabled else None,
            created_at=now,
        )
        pair = self._pair(user.id, session_id, refresh)
        self._session.add(session_row)
        await self._audit(user.id, "auth.login_succeeded", request_id)
        await self._session.commit()
        return pair

    async def resend_verification(self, email: str, request_id: str, client_ip: str) -> None:
        normalized = normalize_email(email)
        if not await self._reserve_outbound_request("resend", normalized, client_ip):
            return
        user = await self._session.scalar(
            select(UserModel).where(UserModel.email_normalized == normalized).with_for_update()
        )
        if user is not None and user.email_verified_at is None:
            token = await self._create_one_time_token(user, "email_verification")
            self._enqueue_email(user, "verify_email", token)
            await self._audit(user.id, "auth.verification_resent", request_id)
            await self._session.commit()
        else:
            await self._session.commit()

    async def verify_email(self, token: str, request_id: str) -> None:
        user_id = await self._session.scalar(
            select(OneTimeTokenModel.user_id).where(
                OneTimeTokenModel.token_hash == hash_token(token),
                OneTimeTokenModel.purpose == "email_verification",
            )
        )
        if user_id is None:
            await self._session.rollback()
            raise AuthenticationError
        user = await self._session.scalar(
            select(UserModel).where(UserModel.id == user_id).with_for_update()
        )
        if user is None:
            await self._session.rollback()
            raise AuthenticationError
        await self._consume_one_time_token(token, "email_verification")
        row = await self._session.scalar(
            select(OneTimeTokenModel).where(
                OneTimeTokenModel.token_hash == hash_token(token),
                OneTimeTokenModel.purpose == "email_verification",
            )
        )
        assert row is not None
        user.email_verified_at = datetime.now(UTC)
        user.updated_at = datetime.now(UTC)
        await self._audit(user.id, "auth.email_verified", request_id)
        await self._session.commit()

    async def request_password_reset(self, email: str, request_id: str, client_ip: str) -> None:
        normalized = normalize_email(email)
        if not await self._reserve_outbound_request("reset", normalized, client_ip):
            return
        user = await self._session.scalar(
            select(UserModel).where(UserModel.email_normalized == normalized).with_for_update()
        )
        if user is not None:
            token = await self._create_one_time_token(user, "password_reset")
            self._enqueue_email(user, "reset_password", token)
            await self._audit(user.id, "auth.password_reset_requested", request_id)
            await self._session.commit()
        else:
            await self._session.commit()

    async def reset_password(self, token: str, password: str, request_id: str) -> None:
        user_id = await self._session.scalar(
            select(OneTimeTokenModel.user_id).where(
                OneTimeTokenModel.token_hash == hash_token(token),
                OneTimeTokenModel.purpose == "password_reset",
            )
        )
        if user_id is None:
            await self._session.rollback()
            raise AuthenticationError
        user = await self._session.scalar(
            select(UserModel).where(UserModel.id == user_id).with_for_update()
        )
        if user is None:
            await self._session.rollback()
            raise AuthenticationError
        await self._consume_one_time_token(token, "password_reset")
        row = await self._session.scalar(
            select(OneTimeTokenModel).where(
                OneTimeTokenModel.token_hash == hash_token(token),
                OneTimeTokenModel.purpose == "password_reset",
            )
        )
        assert row is not None
        user.password_hash = hash_password(password)
        user.updated_at = datetime.now(UTC)
        await self._session.execute(
            update(OneTimeTokenModel)
            .where(
                OneTimeTokenModel.user_id == user.id,
                OneTimeTokenModel.purpose == "password_reset",
                OneTimeTokenModel.consumed_at.is_(None),
            )
            .values(consumed_at=datetime.now(UTC))
        )
        await self._session.execute(
            update(SessionModel)
            .where(SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await self._audit(user.id, "auth.password_reset", request_id)
        await self._session.commit()

    async def _create_one_time_token(self, user: UserModel, purpose: str) -> str:
        now = datetime.now(UTC)
        await self._session.execute(
            update(OneTimeTokenModel)
            .where(
                OneTimeTokenModel.user_id == user.id,
                OneTimeTokenModel.purpose == purpose,
                OneTimeTokenModel.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )
        token = create_opaque_token()
        lifetime = (
            timedelta(hours=self._settings.email_verification_hours)
            if purpose == "email_verification"
            else timedelta(minutes=self._settings.password_reset_minutes)
        )
        self._session.add(
            OneTimeTokenModel(
                id=uuid4(),
                user_id=user.id,
                purpose=purpose,
                token_hash=hash_token(token),
                expires_at=now + lifetime,
                consumed_at=None,
                created_at=now,
            )
        )
        await self._session.flush()
        return token

    def _enqueue_email(self, user: UserModel, template: str, token: str) -> None:
        key = self._settings.email_outbox_encryption_key
        if key is None:
            raise RuntimeError("Email outbox encryption is not configured.")
        self._session.add(
            EmailOutboxModel(
                id=uuid4(),
                user_id=user.id,
                template=template,
                recipient_email=user.email,
                payload_encrypted=encrypt_outbox_payload({"token": token}, key.get_secret_value()),
                created_at=datetime.now(UTC),
                sent_at=None,
            )
        )

    async def _consume_one_time_token(self, token: str, purpose: str) -> None:
        now = datetime.now(UTC)
        row = await self._session.scalar(
            select(OneTimeTokenModel)
            .where(
                OneTimeTokenModel.token_hash == hash_token(token),
                OneTimeTokenModel.purpose == purpose,
            )
            .with_for_update()
        )
        if row is None or row.consumed_at is not None or _as_utc(row.expires_at) <= now:
            await self._session.rollback()
            raise AuthenticationError
        result = await self._session.execute(
            update(OneTimeTokenModel)
            .where(OneTimeTokenModel.id == row.id, OneTimeTokenModel.consumed_at.is_(None))
            .values(consumed_at=now)
        )
        if result.rowcount != 1:
            await self._session.rollback()
            raise AuthenticationError

    def _rate_keys(self, scope: str, email: str, ip: str) -> list[bytes]:
        secret = self._settings.login_rate_limit_hmac_key
        if secret is None:
            secret_value = "local-only-insecure-auth-rate-limit-key"
        else:
            secret_value = secret.get_secret_value()
        return [
            hmac.new(secret_value.encode(), value.encode(), hashlib.sha256).digest()
            for value in (f"{scope}:email:{email}", f"{scope}:ip:{ip}")
        ]

    async def _reserve_rate_attempt(self, key: bytes, now: datetime) -> int:
        existing = await self._session.get(AuthRateLimitModel, key)
        if (
            existing is not None
            and existing.blocked_until is not None
            and _as_utc(existing.blocked_until) > now
        ):
            return self._settings.login_rate_limit_attempts + 1
        window = timedelta(minutes=self._settings.login_rate_limit_window_minutes)
        cutoff = now - window
        threshold = self._settings.login_rate_limit_attempts
        blocked_until = now + window
        table = AuthRateLimitModel.__table__
        insert = pg_insert if self._session.bind.dialect.name == "postgresql" else sqlite_insert
        statement = insert(table).values(
            key_hash=key, window_started_at=now, failure_count=1, blocked_until=None
        )
        existing_window = table.c.window_started_at > cutoff
        next_count = case((existing_window, table.c.failure_count + 1), else_=1)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.key_hash],
            set_={
                "window_started_at": case((existing_window, table.c.window_started_at), else_=now),
                "failure_count": next_count,
                "blocked_until": case((next_count > threshold, blocked_until), else_=None),
            },
        )
        result = await self._session.execute(
            statement.returning(table.c.failure_count, table.c.blocked_until)
        )
        count, blocked_until = result.one()
        return (
            count
            if blocked_until is None or _as_utc(blocked_until) <= now
            else max(count, self._settings.login_rate_limit_attempts + 1)
        )

    async def _reserve_login_attempt(self, key: bytes, now: datetime) -> int:
        existing = await self._session.get(AuthRateLimitModel, key)
        if (
            existing is not None
            and existing.blocked_until is not None
            and _as_utc(existing.blocked_until) > now
        ):
            return self._settings.login_rate_limit_attempts + 1
        cutoff = now - timedelta(minutes=self._settings.login_rate_limit_window_minutes)
        threshold = self._settings.login_rate_limit_attempts
        blocked_until = now + timedelta(minutes=self._settings.login_rate_limit_window_minutes)
        table = AuthRateLimitModel.__table__
        insert = pg_insert if self._session.bind.dialect.name == "postgresql" else sqlite_insert
        statement = insert(table).values(
            key_hash=key,
            window_started_at=now,
            failure_count=0,
            in_flight_count=1,
            blocked_until=None,
        )
        same_window = table.c.window_started_at > cutoff
        failures = case((same_window, table.c.failure_count), else_=0)
        in_flight = case((same_window, table.c.in_flight_count + 1), else_=1)
        over_limit = failures + in_flight > threshold
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.key_hash],
            set_={
                "window_started_at": case((same_window, table.c.window_started_at), else_=now),
                "failure_count": failures,
                "in_flight_count": in_flight,
                "blocked_until": case(
                    (over_limit, blocked_until),
                    (same_window, table.c.blocked_until),
                    else_=None,
                ),
            },
        )
        result = await self._session.execute(
            statement.returning(
                table.c.failure_count, table.c.in_flight_count, table.c.blocked_until
            )
        )
        failure_count, in_flight_count, blocked = result.one()
        if failure_count + in_flight_count > threshold or (
            blocked is not None and _as_utc(blocked) > now
        ):
            await self._session.execute(
                update(AuthRateLimitModel)
                .where(AuthRateLimitModel.key_hash == key)
                .values(
                    in_flight_count=case(
                        (
                            AuthRateLimitModel.in_flight_count > 0,
                            AuthRateLimitModel.in_flight_count - 1,
                        ),
                        else_=0,
                    )
                )
            )
            return threshold + 1
        return failure_count + in_flight_count

    async def _finish_login_attempt(
        self, key: bytes, now: datetime, *, failed: bool, release_reservation: bool = False
    ) -> None:
        window = timedelta(minutes=self._settings.login_rate_limit_window_minutes)
        failures = AuthRateLimitModel.failure_count + (1 if failed else 0)
        in_flight = case(
            (AuthRateLimitModel.in_flight_count > 0, AuthRateLimitModel.in_flight_count - 1),
            else_=0,
        )
        over_limit = failures + in_flight > self._settings.login_rate_limit_attempts
        await self._session.execute(
            update(AuthRateLimitModel)
            .where(AuthRateLimitModel.key_hash == key)
            .values(
                failure_count=failures,
                in_flight_count=in_flight,
                blocked_until=case(
                    (over_limit, now + window),
                    (not failed and not release_reservation, None),
                    else_=AuthRateLimitModel.blocked_until,
                ),
            )
        )
        await self._session.execute(
            delete(AuthRateLimitModel).where(
                AuthRateLimitModel.key_hash == key,
                AuthRateLimitModel.failure_count <= 0,
                AuthRateLimitModel.in_flight_count <= 0,
            )
        )

    async def _reserve_outbound_request(self, scope: str, email: str, ip: str) -> bool:
        now = datetime.now(UTC)
        await self._cleanup_rate_limits(now)
        reserved_keys: list[bytes] = []
        for key in self._rate_keys(scope, email, ip):
            count = await self._reserve_rate_attempt(key, now)
            if count > self._settings.login_rate_limit_attempts:
                for reserved_key in reserved_keys:
                    await self._session.execute(
                        update(AuthRateLimitModel)
                        .where(AuthRateLimitModel.key_hash == reserved_key)
                        .values(
                            failure_count=case(
                                (
                                    AuthRateLimitModel.failure_count > 0,
                                    AuthRateLimitModel.failure_count - 1,
                                ),
                                else_=0,
                            )
                        )
                    )
                    await self._session.execute(
                        delete(AuthRateLimitModel).where(
                            AuthRateLimitModel.key_hash == reserved_key,
                            AuthRateLimitModel.failure_count <= 0,
                            AuthRateLimitModel.in_flight_count <= 0,
                        )
                    )
                await self._session.commit()
                return False
            reserved_keys.append(key)
        return True

    async def reserve_mfa_request(self, email: str, client_ip: str) -> bool:
        allowed = await self._reserve_outbound_request("mfa", normalize_email(email), client_ip)
        await self._session.commit()
        return allowed

    async def _cleanup_rate_limits(self, now: datetime) -> None:
        cutoff = now - timedelta(minutes=2 * self._settings.login_rate_limit_window_minutes)
        await self._session.execute(
            delete(AuthRateLimitModel).where(AuthRateLimitModel.window_started_at < cutoff)
        )

    async def refresh(self, refresh_token: str, request_id: str) -> TokenPair:
        now = datetime.now(UTC)
        token_hash = hash_token(refresh_token)
        row = await self._session.scalar(
            select(SessionModel).where(SessionModel.token_hash == token_hash).with_for_update()
        )
        if row is None:
            await self._audit(None, "auth.refresh_invalid", request_id)
            await self._session.commit()
            raise AuthenticationError
        if row.revoked_at is not None:
            revoked = await self._session.execute(
                update(SessionModel)
                .where(
                    SessionModel.refresh_family_id == row.refresh_family_id,
                    SessionModel.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            if revoked.rowcount:
                await self._audit(row.user_id, "auth.refresh_replay", request_id)
                await self._session.commit()
            else:
                await self._session.rollback()
            raise AuthenticationError
        if _as_utc(row.expires_at) <= now:
            await self._audit(row.user_id, "auth.refresh_expired", request_id)
            await self._session.commit()
            raise AuthenticationError

        next_token = create_opaque_token()
        next_id = uuid4()
        next_row = SessionModel(
            id=next_id,
            user_id=row.user_id,
            token_hash=hash_token(next_token),
            refresh_family_id=row.refresh_family_id,
            expires_at=now + timedelta(days=self._settings.refresh_token_days),
            revoked_at=None,
            replaced_by_id=None,
            mfa_verified_at=row.mfa_verified_at,
            created_at=now,
        )
        pair = self._pair(row.user_id, next_id, next_token)
        self._session.add(next_row)
        await self._session.flush()
        replaced = await self._session.execute(
            update(SessionModel)
            .where(SessionModel.id == row.id, SessionModel.revoked_at.is_(None))
            .values(revoked_at=now, replaced_by_id=next_id)
        )
        if replaced.rowcount != 1:
            await self._session.rollback()
            await self._session.refresh(row)
            if row.revoked_at is not None:
                await self._session.execute(
                    update(SessionModel)
                    .where(
                        SessionModel.refresh_family_id == row.refresh_family_id,
                        SessionModel.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
                await self._audit(row.user_id, "auth.refresh_replay", request_id)
                await self._session.commit()
            raise AuthenticationError
        await self._audit(row.user_id, "auth.refresh_succeeded", request_id)
        await self._session.commit()
        return pair

    async def logout(self, refresh_token: str, request_id: str) -> None:
        row = await self._session.scalar(
            select(SessionModel).where(SessionModel.token_hash == hash_token(refresh_token))
        )
        if row is not None and row.revoked_at is None:
            now = datetime.now(UTC)
            await self._session.execute(
                update(SessionModel)
                .where(
                    SessionModel.refresh_family_id == row.refresh_family_id,
                    SessionModel.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            await self._audit(row.user_id, "auth.logout", request_id)
            await self._session.commit()

    async def get_me(self, user_id: UUID) -> UserModel | None:
        return await self._session.get(UserModel, user_id)

    def _pair(self, user_id: UUID, session_id: UUID, refresh: str) -> TokenPair:
        if not self._settings.jwt_private_key or not self._settings.jwt_issuer:
            raise RuntimeError("JWT signing is not configured.")
        minutes = self._settings.access_token_minutes
        return TokenPair(
            access_token=create_access_token(
                user_id,
                session_id,
                self._settings.jwt_private_key.get_secret_value(),
                self._settings.jwt_issuer,
                self._settings.jwt_audience,
                minutes,
                key_id=self._settings.jwt_key_id,
            ),
            refresh_token=refresh,
            expires_in=minutes * 60,
        )

    async def _audit(self, user_id: UUID | None, event: str, request_id: str) -> None:
        self._session.add(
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


def normalize_email(email: str) -> str:
    normalized = email.strip().casefold()
    if not normalized or len(normalized) > 320 or "@" not in normalized:
        raise ValueError("A valid email address is required.")
    return normalized


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
