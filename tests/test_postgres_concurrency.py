"""Concurrency and isolation acceptance tests against a migrated PostgreSQL database."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.auth import AuthenticationError, AuthService
from finpilot_ai_backend.application.email_outbox import EmailOutboxWorker
from finpilot_ai_backend.application.mfa import verify_and_consume_code
from finpilot_ai_backend.application.ports.email import EmailMessage, EmailReceipt
from finpilot_ai_backend.domain.permissions import BusinessRole
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import (
    AuthRateLimitModel,
    BusinessModel,
    EmailOutboxModel,
    MFARecoveryCodeModel,
    OnboardingProgressModel,
    OpeningBalanceBatchModel,
    SessionModel,
    UserBusinessAccessModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import (
    create_access_token,
    create_opaque_token,
    encrypt_mfa_secret,
    encrypt_outbox_payload,
    hash_password,
    hash_token,
)
from finpilot_ai_backend.main import create_app

TEST_API_KEY = "postgres-integration-only-api-key"
TEST_PASSWORD = "postgres-test-password-strong"


class _BlockingProvider:
    def __init__(self):
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.keys = []

    async def send(self, message: EmailMessage, *, idempotency_key: str) -> EmailReceipt:
        self.keys.append(idempotency_key)
        self.entered.set()
        await self.release.wait()
        return EmailReceipt("postgres-email-worker-test")


def _postgres_url() -> str:
    value = os.getenv("TEST_POSTGRES_URL")
    if value:
        return value
    if os.getenv("CI"):
        pytest.fail("CI must configure TEST_POSTGRES_URL; PostgreSQL tests cannot be skipped.")
    pytest.skip("Set TEST_POSTGRES_URL to run PostgreSQL integration tests.")


def _settings(url: str) -> Settings:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return Settings(
        _env_file=None,
        environment="test",
        database_url=url,
        demo_api_key=TEST_API_KEY,
        jwt_private_key=private_pem,
        jwt_public_key=public_pem,
        email_outbox_encryption_key=Fernet.generate_key().decode(),
        mfa_encryption_key=Fernet.generate_key().decode(),
        login_rate_limit_hmac_key="postgres-test-rate-limit-key-with-more-than-32",
        login_rate_limit_attempts=30,
    )


@pytest_asyncio.fixture
async def postgres():
    url = _postgres_url()
    engine = create_async_engine(url, pool_size=10, max_overflow=5)
    async with engine.connect() as connection:
        version = await connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert version == "0009_accounting_engine", (
            "Run all Alembic migrations against TEST_POSTGRES_URL before the integration suite."
        )
        server_version = await connection.scalar(text("SHOW server_version"))
    yield async_sessionmaker(engine, expire_on_commit=False), _settings(url), server_version
    await engine.dispose()


async def _new_user(sessions):
    user_id = uuid4()
    email = f"concurrency-{user_id.hex}@example.test"
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        session.add(
            UserModel(
                id=user_id,
                email=email,
                email_normalized=email,
                password_hash=hash_password(TEST_PASSWORD),
                email_verified_at=now,
                mfa_secret_encrypted=None,
                mfa_enabled=False,
                mfa_last_used_step=None,
                created_at=now,
                updated_at=now,
            )
        )
    return user_id, email


@pytest.mark.asyncio
async def test_postgres_concurrent_refresh_has_one_winner_and_replay_revokes_family(postgres):
    sessions, settings, server_version = postgres
    user_id, _ = await _new_user(sessions)
    original_token = create_opaque_token()
    session_id = uuid4()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        session.add(
            SessionModel(
                id=session_id,
                user_id=user_id,
                token_hash=hash_token(original_token),
                refresh_family_id=session_id,
                expires_at=now + timedelta(days=7),
                revoked_at=None,
                replaced_by_id=None,
                mfa_verified_at=None,
                created_at=now,
            )
        )

    start = asyncio.Event()

    async def refresh_once():
        async with sessions() as session:
            await start.wait()
            try:
                return await AuthService(session, settings).refresh(original_token, str(uuid4()))
            except AuthenticationError:
                return None

    requests = [asyncio.create_task(refresh_once()) for _ in range(2)]
    start.set()
    results = await asyncio.gather(*requests)
    successful = [result for result in results if result is not None]
    assert len(successful) == 1, f"PostgreSQL {server_version}: expected one refresh winner."
    async with sessions() as session:
        family = (
            await session.scalars(
                select(SessionModel).where(SessionModel.refresh_family_id == session_id)
            )
        ).all()
        # Existing policy revokes the family when concurrent reuse is observed.
        assert len(family) == 2
        assert all(item.revoked_at is not None for item in family)


@pytest.mark.asyncio
async def test_postgres_password_reset_racing_login_leaves_no_pre_reset_session_valid(postgres):
    sessions, settings, _ = postgres
    user_id, email = await _new_user(sessions)
    reset_token = create_opaque_token()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        from finpilot_ai_backend.infrastructure.database.models import OneTimeTokenModel

        session.add(
            OneTimeTokenModel(
                id=uuid4(),
                user_id=user_id,
                purpose="password_reset",
                token_hash=hash_token(reset_token),
                expires_at=now + timedelta(minutes=30),
                consumed_at=None,
                created_at=now,
            )
        )

    start = asyncio.Event()

    async def reset():
        async with sessions() as session:
            await start.wait()
            await AuthService(session, settings).reset_password(
                reset_token, "postgres-test-password-after-reset", str(uuid4())
            )

    async def login_old_password():
        async with sessions() as session:
            await start.wait()
            try:
                return await AuthService(session, settings).login(
                    email, TEST_PASSWORD, str(uuid4()), "127.0.0.20"
                )
            except AuthenticationError:
                return None

    login_task = asyncio.create_task(login_old_password())
    reset_task = asyncio.create_task(reset())
    start.set()
    old_login = await login_task
    await reset_task
    async with sessions() as session:
        rows = (
            await session.scalars(select(SessionModel).where(SessionModel.user_id == user_id))
        ).all()
        assert all(row.revoked_at is not None for row in rows)
        if old_login is not None:
            assert any(row.token_hash == hash_token(old_login.refresh_token) for row in rows)


@pytest.mark.asyncio
async def test_postgres_email_verification_token_is_consumed_once_concurrently(postgres):
    sessions, settings, _ = postgres
    user_id, _ = await _new_user(sessions)
    token = create_opaque_token()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        from finpilot_ai_backend.infrastructure.database.models import OneTimeTokenModel

        session.add(
            OneTimeTokenModel(
                id=uuid4(),
                user_id=user_id,
                purpose="email_verification",
                token_hash=hash_token(token),
                expires_at=now + timedelta(hours=1),
                consumed_at=None,
                created_at=now,
            )
        )

    start = asyncio.Event()

    async def consume():
        async with sessions() as session:
            await start.wait()
            try:
                await AuthService(session, settings).verify_email(token, str(uuid4()))
                return True
            except AuthenticationError:
                return False

    tasks = [asyncio.create_task(consume()) for _ in range(2)]
    start.set()
    assert sum(await asyncio.gather(*tasks)) == 1


@pytest.mark.asyncio
async def test_postgres_concurrent_login_reservations_preserve_rate_limit(postgres):
    sessions, settings, _ = postgres
    user_id, email = await _new_user(sessions)
    settings.login_rate_limit_attempts = 4
    settings.login_rate_limit_window_minutes = 5
    start = asyncio.Event()

    async def fail_login(index):
        async with sessions() as session:
            await start.wait()
            try:
                await AuthService(session, settings).login(
                    email, f"wrong-password-{index}", str(uuid4()), "192.0.2.44"
                )
            except AuthenticationError:
                return "failed"
            except Exception as exc:
                return type(exc).__name__
            return "unexpected_success"

    tasks = [asyncio.create_task(fail_login(index)) for index in range(8)]
    start.set()
    outcomes = await asyncio.gather(*tasks)
    assert set(outcomes) <= {"failed", "RateLimited"}
    assert "RateLimited" in outcomes
    async with sessions() as session:
        email_key, ip_key = AuthService(session, settings)._rate_keys("login", email, "192.0.2.44")
    async with sessions() as session:
        rows = (
            await session.scalars(
                select(AuthRateLimitModel).where(
                    AuthRateLimitModel.key_hash.in_([email_key, ip_key])
                )
            )
        ).all()
    assert len(rows) >= 1
    assert all(row.in_flight_count == 0 for row in rows)
    ip_row = next(row for row in rows if row.key_hash == ip_key)
    assert ip_row.blocked_until is not None


@pytest.mark.asyncio
async def test_postgres_mfa_recovery_code_is_consumed_once_under_concurrency(postgres):
    sessions, settings, _ = postgres
    user_id = uuid4()
    email = f"mfa-race-{user_id.hex}@example.test"
    recovery_code = uuid4().hex.upper()
    secret = "JBSWY3DPEHPK3PXP"
    now = datetime.now(UTC)
    with_key = settings.mfa_encryption_key.get_secret_value()
    async with sessions() as session, session.begin():
        user = UserModel(
            id=user_id,
            email=email,
            email_normalized=email.casefold(),
            password_hash=hash_password(TEST_PASSWORD),
            email_verified_at=now,
            mfa_secret_encrypted=encrypt_mfa_secret(secret.encode(), with_key),
            mfa_enabled=True,
            mfa_last_used_step=None,
            created_at=now,
            updated_at=now,
        )
        session.add(user)
        await session.flush()
        session.add(
            MFARecoveryCodeModel(
                id=uuid4(),
                user_id=user_id,
                code_hash=hash_token(recovery_code),
                consumed_at=None,
                created_at=now,
            )
        )

    start = asyncio.Event()

    async def consume_recovery():
        async with sessions() as session:
            await start.wait()
            user = await session.get(UserModel, user_id)
            result = await verify_and_consume_code(session, user, settings, recovery_code)
            await session.commit()
            return result

    tasks = [asyncio.create_task(consume_recovery()) for _ in range(2)]
    start.set()
    results = await asyncio.gather(*tasks)
    assert sum(results) == 1
    async with sessions() as session:
        recovery = await session.scalar(
            select(MFARecoveryCodeModel).where(MFARecoveryCodeModel.user_id == user_id)
        )
        assert recovery.consumed_at is not None


@pytest.mark.asyncio
async def test_postgres_concurrent_onboarding_drafts_return_version_conflict(postgres):
    sessions, settings, _ = postgres
    user_id, _ = await _new_user(sessions)
    business_id = uuid4()
    now = datetime.now(UTC)
    session_id = uuid4()
    refresh_token = create_opaque_token()
    async with sessions() as session, session.begin():
        session.add(
            BusinessModel(
                id=business_id,
                name=f"Draft race {business_id.hex[:8]}",
                timezone="Asia/Ho_Chi_Minh",
                currency="VND",
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            UserBusinessAccessModel(
                id=uuid4(),
                user_id=user_id,
                business_id=business_id,
                role=BusinessRole.OWNER.value,
                created_at=now,
            )
        )
        session.add(
            OnboardingProgressModel(
                business_id=business_id,
                current_step="business_profile",
                status="in_progress",
                draft_json="{}",
                version=0,
                updated_at=now,
            )
        )
        session.add(
            SessionModel(
                id=session_id,
                user_id=user_id,
                token_hash=hash_token(refresh_token),
                refresh_family_id=session_id,
                expires_at=now + timedelta(days=7),
                revoked_at=None,
                replaced_by_id=None,
                mfa_verified_at=None,
                created_at=now,
            )
        )
    access_token = create_access_token(
        user_id,
        session_id,
        settings.jwt_private_key.get_secret_value(),
        settings.jwt_issuer,
        settings.jwt_audience,
        settings.access_token_minutes,
        key_id=settings.jwt_key_id,
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            start = asyncio.Event()
            headers = {
                "Authorization": f"Bearer {access_token}",
                "X-Business-ID": str(business_id),
                "X-API-Key": TEST_API_KEY,
            }

            async def save(step):
                await start.wait()
                return await client.put(
                    "/api/v1/onboarding/draft",
                    headers=headers,
                    json={
                        "step": "business_profile",
                        "data": {"value": step},
                        "expected_version": 0,
                    },
                )

            tasks = [asyncio.create_task(save("one")), asyncio.create_task(save("two"))]
            start.set()
            responses = await asyncio.gather(*tasks)
    assert sorted(response.status_code for response in responses) == [200, 409]
    assert (
        next(response.json()["version"] for response in responses if response.status_code == 200)
        == 1
    )


@pytest.mark.asyncio
async def test_postgres_concurrent_opening_import_same_scope_returns_conflict(postgres):
    sessions, settings, _ = postgres
    user_id, _ = await _new_user(sessions)
    business_id = uuid4()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        session.add(
            BusinessModel(
                id=business_id,
                name=f"Opening race {business_id.hex[:8]}",
                timezone="Asia/Ho_Chi_Minh",
                currency="VND",
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            UserBusinessAccessModel(
                id=uuid4(),
                user_id=user_id,
                business_id=business_id,
                role=BusinessRole.CHIEF_ACCOUNTANT.value,
                created_at=now,
            )
        )
    session_id = uuid4()
    refresh_token = create_opaque_token()
    async with sessions() as session, session.begin():
        session.add(
            SessionModel(
                id=session_id,
                user_id=user_id,
                token_hash=hash_token(refresh_token),
                refresh_family_id=session_id,
                expires_at=now + timedelta(days=7),
                revoked_at=None,
                replaced_by_id=None,
                mfa_verified_at=None,
                created_at=now,
            )
        )
    access_token = create_access_token(
        user_id,
        session_id,
        settings.jwt_private_key.get_secret_value(),
        settings.jwt_issuer,
        settings.jwt_audience,
        settings.access_token_minutes,
        key_id=settings.jwt_key_id,
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            start = asyncio.Event()
            headers = {
                "Authorization": f"Bearer {access_token}",
                "X-Business-ID": str(business_id),
                "X-API-Key": TEST_API_KEY,
            }
            content = b"account_code,debit,credit\n111,100,0\n411,0,100\n"

            async def upload():
                await start.wait()
                return await client.post(
                    "/api/v1/onboarding/opening-balances/import",
                    headers=headers,
                    data={"scope_key": "same-opening-scope"},
                    files={"file": ("opening.csv", content, "text/csv")},
                )

            tasks = [asyncio.create_task(upload()) for _ in range(2)]
            start.set()
            responses = await asyncio.gather(*tasks)
    assert sorted(response.status_code for response in responses) == [201, 409]
    async with sessions() as session:
        batches = (
            await session.scalars(
                select(OpeningBalanceBatchModel).where(
                    OpeningBalanceBatchModel.business_id == business_id
                )
            )
        ).all()
    assert len(batches) == 1


@pytest.mark.asyncio
async def test_postgres_concurrent_email_workers_claim_outbox_row_once(postgres):
    sessions, settings, _ = postgres
    user_id, email = await _new_user(sessions)
    message_id = uuid4()
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        session.add(
            EmailOutboxModel(
                id=message_id,
                user_id=user_id,
                template="verify_email",
                recipient_email=email,
                payload_encrypted=encrypt_outbox_payload(
                    {"token": "postgres-worker-token"},
                    settings.email_outbox_encryption_key.get_secret_value(),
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
        )
    provider = _BlockingProvider()
    options = {
        "encryption_key": settings.email_outbox_encryption_key.get_secret_value(),
        "public_app_url": "https://app.example.test",
    }
    first_worker = EmailOutboxWorker(sessions, provider, **options)
    second_worker = EmailOutboxWorker(sessions, provider, **options)
    first = asyncio.create_task(first_worker.run_once())
    await asyncio.wait_for(provider.entered.wait(), timeout=5)
    assert await second_worker.run_once() is False
    provider.release.set()
    assert await first is True
    assert len(provider.keys) == 1
    async with sessions() as session:
        row = await session.get(EmailOutboxModel, message_id)
        assert row.sent_at is not None and row.attempts == 1
