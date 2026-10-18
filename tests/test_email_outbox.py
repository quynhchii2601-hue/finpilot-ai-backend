from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.email_outbox import EmailOutboxWorker
from finpilot_ai_backend.application.ports.email import (
    EmailDeliveryError,
    EmailMessage,
    EmailReceipt,
)
from finpilot_ai_backend.infrastructure.database.models import Base, EmailOutboxModel, UserModel
from finpilot_ai_backend.infrastructure.email.resend import ResendEmailProvider
from finpilot_ai_backend.infrastructure.security import encrypt_outbox_payload


class FakeProvider:
    def __init__(self, errors=(), entered=None, release=None):
        self.errors = list(errors)
        self.entered = entered
        self.release = release
        self.messages = []
        self.keys = []

    async def send(self, message: EmailMessage, *, idempotency_key: str) -> EmailReceipt:
        self.messages.append(message)
        self.keys.append(idempotency_key)
        if self.entered is not None:
            self.entered.set()
        if self.release is not None:
            await self.release.wait()
        if self.errors:
            raise self.errors.pop(0)
        return EmailReceipt("resend-test-message-id")


@pytest.fixture
async def email_db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'email.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def add_outbox(sessions, template="verify_email", payload=None):
    user_id = uuid4()
    email = f"{user_id.hex}@example.test"
    key = Fernet.generate_key().decode()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        session.add(
            UserModel(
                id=user_id,
                email=email,
                email_normalized=email,
                password_hash="test-only-hash",
                email_verified_at=None,
                mfa_secret_encrypted=None,
                mfa_enabled=False,
                mfa_last_used_step=None,
                created_at=now,
                updated_at=now,
            )
        )
        row = EmailOutboxModel(
            id=uuid4(),
            user_id=user_id,
            template=template,
            recipient_email=email,
            payload_encrypted=encrypt_outbox_payload(
                payload or {"token": "secret-test-token"}, key
            ),
            created_at=now,
            sent_at=None,
            attempts=0,
            available_at=None,
            locked_at=None,
            dead_lettered_at=None,
            last_error=None,
            last_attempt_at=None,
            first_attempt_at=None,
            provider_message_id=None,
        )
        session.add(row)
    return row.id, key, email


def make_worker(sessions, provider, key, max_attempts=3):
    return EmailOutboxWorker(
        sessions,
        provider,
        encryption_key=key,
        public_app_url="https://app.example.test",
        max_attempts=max_attempts,
        retry_base_seconds=0,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("template", "payload", "subject_fragment"),
    [
        ("verify_email", {"token": "verify-secret"}, "Verify"),
        ("reset_password", {"token": "reset-secret"}, "Reset"),
        (
            "business_invitation",
            {"token": "invite-secret", "business_name": "Acme", "role": "accounting_staff"},
            "Acme",
        ),
    ],
)
async def test_outbox_worker_sends_supported_templates(
    email_db, template, payload, subject_fragment
):
    row_id, key, recipient = await add_outbox(email_db, template, payload)
    provider = FakeProvider()
    assert await make_worker(email_db, provider, key).run_once() is True
    assert provider.messages[0].recipient == recipient
    assert subject_fragment in provider.messages[0].subject
    assert payload["token"] in provider.messages[0].text
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        assert row.sent_at is not None
        assert row.provider_message_id == "resend-test-message-id"
        assert row.attempts == 1
        assert row.payload_encrypted != payload["token"].encode()


@pytest.mark.asyncio
async def test_outbox_worker_retries_with_same_idempotency_key(email_db):
    row_id, key, _ = await add_outbox(email_db)
    provider = FakeProvider([EmailDeliveryError("http_503", retryable=True)])
    worker = make_worker(email_db, provider, key, max_attempts=2)
    await worker.run_once()
    async with email_db() as session, session.begin():
        row = await session.get(EmailOutboxModel, row_id)
        assert row.last_error == "http_503"
        assert row.sent_at is None and row.dead_lettered_at is None
        assert row.available_at is not None
        row.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await worker.run_once()
    assert provider.keys[0] == provider.keys[1]
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        assert row.sent_at is not None and row.attempts == 2


@pytest.mark.asyncio
async def test_outbox_worker_dead_letters_after_retry_limit(email_db):
    row_id, key, _ = await add_outbox(email_db)
    provider = FakeProvider(
        [
            EmailDeliveryError("provider_unavailable", retryable=True),
            EmailDeliveryError("provider_unavailable", retryable=True),
        ]
    )
    worker = make_worker(email_db, provider, key, max_attempts=2)
    await worker.run_once()
    async with email_db() as session, session.begin():
        row = await session.get(EmailOutboxModel, row_id)
        row.available_at = datetime.now(UTC) - timedelta(seconds=1)
    await worker.run_once()
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        assert row.dead_lettered_at is not None
        assert row.attempts == 2
        assert row.last_error == "provider_unavailable"


@pytest.mark.asyncio
async def test_worker_crash_claims_cannot_exceed_max_attempts(email_db):
    row_id, key, _ = await add_outbox(email_db)
    worker = make_worker(email_db, FakeProvider(), key, max_attempts=1)
    assert await worker._claim() is not None
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        row.locked_at = datetime.now(UTC) - timedelta(minutes=10)
        await session.commit()
    assert await worker.run_once() is False
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        assert row.attempts == 1
        assert row.dead_lettered_at is not None
        assert row.last_error == "max_attempts_exhausted"


@pytest.mark.asyncio
async def test_outbox_worker_dead_letters_permanent_provider_failure(email_db):
    row_id, key, _ = await add_outbox(email_db)
    provider = FakeProvider([EmailDeliveryError("invalid_recipient", retryable=False)])
    await make_worker(email_db, provider, key).run_once()
    async with email_db() as session:
        row = await session.get(EmailOutboxModel, row_id)
        assert row.dead_lettered_at is not None
        assert row.sent_at is None
        assert row.attempts == 1
        assert row.last_error == "invalid_recipient"


@pytest.mark.asyncio
async def test_resend_adapter_sends_idempotency_key_without_leaking_provider_error():
    requests = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"id": "resend-message-1"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = ResendEmailProvider(client, "resend-secret", "FinPilot <test@example.test>")
        receipt = await provider.send(
            EmailMessage("user@example.test", "Subject", "<p>body</p>", "body"),
            idempotency_key="finpilot-email/test-id",
        )
    assert receipt.provider_message_id == "resend-message-1"
    assert requests[0].headers["Idempotency-Key"] == "finpilot-email/test-id"
    assert requests[0].headers["Authorization"] == "Bearer resend-secret"


@pytest.mark.asyncio
@pytest.mark.parametrize(("status", "retryable"), [(422, False), (429, True), (503, True)])
async def test_resend_adapter_classifies_provider_failures(status, retryable):
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"name": "safe_error_code", "message": "sensitive body"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = ResendEmailProvider(client, "resend-secret", "FinPilot <test@example.test>")
        with pytest.raises(EmailDeliveryError) as error:
            await provider.send(
                EmailMessage("user@example.test", "Subject", "html", "text"),
                idempotency_key="key",
            )
    assert error.value.retryable is retryable
    assert "sensitive" not in str(error.value)
