"""Leased, retryable transactional email outbox worker."""

import html
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finpilot_ai_backend.application.ports.email import (
    EmailDeliveryError,
    EmailMessage,
    EmailProvider,
)
from finpilot_ai_backend.infrastructure.database.models import EmailOutboxModel
from finpilot_ai_backend.infrastructure.security import decrypt_outbox_payload

RESEND_IDEMPOTENCY_WINDOW = timedelta(hours=23)


@dataclass(frozen=True, slots=True)
class _ClaimedEmail:
    id: UUID
    template: str
    recipient: str
    payload: bytes
    attempts: int
    first_attempt_at: datetime


class EmailOutboxWorker:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        provider: EmailProvider,
        *,
        encryption_key: str,
        public_app_url: str,
        max_attempts: int = 8,
        retry_base_seconds: int = 30,
        lease_seconds: int = 300,
    ) -> None:
        self._sessions = sessions
        self._provider = provider
        self._encryption_key = encryption_key
        self._public_app_url = public_app_url.rstrip("/")
        self._max_attempts = max_attempts
        self._retry_base_seconds = retry_base_seconds
        self._lease_seconds = lease_seconds

    async def run_once(self) -> bool:
        claimed = await self._claim()
        if claimed is None:
            return False
        try:
            payload = decrypt_outbox_payload(claimed.payload, self._encryption_key)
            message = self._render(claimed.template, claimed.recipient, payload)
            receipt = await self._provider.send(
                message, idempotency_key=f"finpilot-email/{claimed.id}"
            )
        except EmailDeliveryError as exc:
            await self._record_failure(claimed, exc)
            return True
        except Exception:
            # Never retain provider exception text: it may contain request data or secrets.
            await self._record_failure(
                claimed,
                EmailDeliveryError("delivery_unknown", retryable=True, ambiguous=True),
            )
            return True

        async with self._sessions() as session, session.begin():
            row = await session.scalar(
                select(EmailOutboxModel)
                .where(EmailOutboxModel.id == claimed.id, EmailOutboxModel.sent_at.is_(None))
                .with_for_update()
            )
            if row is not None:
                row.sent_at = datetime.now(UTC)
                row.locked_at = None
                row.provider_message_id = receipt.provider_message_id[:128]
                row.last_error = None
        return True

    async def _claim(self) -> _ClaimedEmail | None:
        now = datetime.now(UTC)
        lease_cutoff = now - timedelta(seconds=self._lease_seconds)
        async with self._sessions() as session, session.begin():
            row = await session.scalar(
                select(EmailOutboxModel)
                .where(
                    EmailOutboxModel.sent_at.is_(None),
                    EmailOutboxModel.dead_lettered_at.is_(None),
                    or_(
                        EmailOutboxModel.available_at.is_(None),
                        EmailOutboxModel.available_at <= now,
                    ),
                    or_(
                        EmailOutboxModel.locked_at.is_(None),
                        EmailOutboxModel.locked_at < lease_cutoff,
                    ),
                )
                .order_by(EmailOutboxModel.created_at, EmailOutboxModel.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if row is None:
                return None
            first_attempt = _as_utc(row.first_attempt_at) if row.first_attempt_at else now
            if row.attempts > 0 and now - first_attempt >= RESEND_IDEMPOTENCY_WINDOW:
                row.dead_lettered_at = now
                row.last_error = "idempotency_window_expired"
                row.locked_at = None
                return None
            if row.attempts >= self._max_attempts:
                row.dead_lettered_at = now
                row.last_error = "max_attempts_exhausted"
                row.locked_at = None
                return None
            row.first_attempt_at = first_attempt
            row.last_attempt_at = now
            row.attempts += 1
            row.locked_at = now
            return _ClaimedEmail(
                id=row.id,
                template=row.template,
                recipient=row.recipient_email,
                payload=row.payload_encrypted,
                attempts=row.attempts,
                first_attempt_at=first_attempt,
            )

    async def _record_failure(self, claimed: _ClaimedEmail, error: EmailDeliveryError) -> None:
        now = datetime.now(UTC)
        async with self._sessions() as session, session.begin():
            row = await session.scalar(
                select(EmailOutboxModel)
                .where(EmailOutboxModel.id == claimed.id, EmailOutboxModel.sent_at.is_(None))
                .with_for_update()
            )
            if row is None:
                return
            row.locked_at = None
            row.last_error = _safe_error_code(error.code)
            window_expired = (
                error.ambiguous and now - claimed.first_attempt_at >= RESEND_IDEMPOTENCY_WINDOW
            )
            if not error.retryable or row.attempts >= self._max_attempts or window_expired:
                row.dead_lettered_at = now
                return
            delay = min(self._retry_base_seconds * (2 ** (row.attempts - 1)), 6 * 60 * 60)
            row.available_at = now + timedelta(seconds=delay)

    def _render(self, template: str, recipient: str, payload: dict[str, str]) -> EmailMessage:
        token = quote(payload.get("token", ""), safe="")
        if not token:
            raise EmailDeliveryError("payload_invalid", retryable=False)
        if template == "verify_email":
            url = f"{self._public_app_url}/auth/verify-email?token={token}"
            subject, action = "Verify your FinPilot account", "Verify email"
            detail = "Confirm your email address to activate your account."
        elif template == "reset_password":
            url = f"{self._public_app_url}/auth/reset-password?token={token}"
            subject, action = "Reset your FinPilot password", "Reset password"
            detail = "Use this one-time link to choose a new password."
        elif template == "business_invitation":
            url = f"{self._public_app_url}/invitations/accept?token={token}"
            business = html.escape(payload.get("business_name", "a business"))
            role = html.escape(payload.get("role", "member"))
            subject, action = f"Invitation to {business}", "Accept invitation"
            detail = f"You were invited to join {business} as {role}."
        else:
            raise EmailDeliveryError("template_unsupported", retryable=False)
        safe_url = html.escape(url, quote=True)
        body = f"{detail}\n\n{action}: {url}"
        markup = (
            "<html><body><p>"
            + html.escape(detail)
            + f'</p><p><a href="{safe_url}">{html.escape(action)}</a></p></body></html>'
        )
        return EmailMessage(recipient=recipient, subject=subject, html=markup, text=body)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _safe_error_code(value: str) -> str:
    safe = "".join(ch for ch in value.casefold() if ch.isalnum() or ch in "_-")
    return safe[:64] or "delivery_failed"
