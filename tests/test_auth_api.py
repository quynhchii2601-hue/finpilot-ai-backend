from datetime import UTC, datetime, timedelta

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select, update

from finpilot_ai_backend.application.auth import AuthenticationError, AuthService, RateLimited
from finpilot_ai_backend.infrastructure.database.models import (
    AuthRateLimitModel,
    EmailOutboxModel,
    OneTimeTokenModel,
    SessionModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import (
    decrypt_outbox_payload,
    generate_totp,
    hash_token,
)


@pytest.mark.asyncio
async def test_registration_login_refresh_replay_revokes_family(client, app):
    registered = await client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "a-long-test-password"},
    )
    assert registered.status_code == 201
    duplicate = await client.post(
        "/api/v1/auth/register",
        json={"email": "OWNER@example.com", "password": "another-long-password"},
    )
    assert duplicate.status_code == registered.status_code
    assert duplicate.json() == registered.json()

    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == "owner@example.com")
        )
        assert user is not None
        user.email_verified_at = datetime.now(UTC)
        await session.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "a-long-test-password"},
    )
    assert login.status_code == 200
    first = login.json()
    assert first["token_type"] == "bearer"

    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {first['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == "owner@example.com"

    refreshed = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )
    assert refreshed.status_code == 200
    second = refreshed.json()
    assert second["refresh_token"] != first["refresh_token"]

    replay = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )
    assert replay.status_code == 401
    old_access = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {second['access_token']}"}
    )
    assert old_access.status_code == 401

    async with app.state.container.sessions() as session:
        rows = (await session.scalars(select(SessionModel))).all()
        assert len(rows) == 2
        assert all(row.revoked_at is not None for row in rows)


@pytest.mark.asyncio
async def test_logout_revokes_refresh_and_access_session(client, app):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "logout@example.com", "password": "a-long-test-password"},
    )
    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == "logout@example.com")
        )
        user.email_verified_at = datetime.now(UTC)
        await session.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "logout@example.com", "password": "a-long-test-password"},
    )
    tokens = login.json()
    logout = await client.post(
        "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
    )
    assert logout.status_code == 204
    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 401


@pytest.mark.asyncio
async def test_access_token_rejects_tampered_signature(client, app):
    token_pair = await _verified_login(client, app, "tampered@example.com")
    token = token_pair["access_token"]
    parts = token.split(".")
    parts[1] = ("A" if parts[1][0] != "A" else "B") + parts[1][1:]
    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {'.'.join(parts)}"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_expired_refresh_token_is_rejected(client, app):
    token_pair = await _verified_login(client, app, "expired@example.com")
    token = token_pair["refresh_token"]
    async with app.state.container.sessions() as session:
        row = await session.scalar(
            select(SessionModel).where(SessionModel.token_hash == hash_token(token))
        )
        await session.execute(
            update(SessionModel)
            .where(SessionModel.id == row.id)
            .values(expires_at=datetime(2020, 1, 1, tzinfo=UTC))
        )
        await session.commit()
    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})
    assert response.status_code == 401


async def _verified_login(client, app, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password"},
    )
    async with app.state.container.sessions() as session:
        user = await session.scalar(select(UserModel).where(UserModel.email_normalized == email))
        user.email_verified_at = datetime.now(UTC)
        await session.commit()
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-long-test-password"},
    )
    assert response.status_code == 200
    return response.json()


@pytest.mark.asyncio
async def test_email_verification_and_password_reset_tokens_are_single_use(client, app):
    registered = await client.post(
        "/api/v1/auth/register",
        json={"email": "verify@example.com", "password": "initial-long-password"},
    )
    assert registered.status_code == 201
    async with app.state.container.sessions() as session:
        outbox = await session.scalar(select(EmailOutboxModel))
        old_token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
        token_row = await session.scalar(
            select(OneTimeTokenModel).where(OneTimeTokenModel.token_hash == hash_token(old_token))
        )
        assert token_row is not None
        assert old_token != token_row.token_hash.hex()

    resent = await client.post(
        "/api/v1/auth/resend-verification", json={"email": "verify@example.com"}
    )
    assert resent.status_code == 202
    async with app.state.container.sessions() as session:
        outbox = await session.scalar(
            select(EmailOutboxModel)
            .where(EmailOutboxModel.template == "verify_email")
            .order_by(EmailOutboxModel.created_at.desc())
        )
        token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]

    old_replay = await client.post("/api/v1/auth/verify-email", json={"token": old_token})
    assert old_replay.status_code == 400
    verified = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 204
    replay = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert replay.status_code == 400

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "verify@example.com", "password": "initial-long-password"},
    )
    assert login.status_code == 200
    old_access = login.json()["access_token"]
    old_refresh = login.json()["refresh_token"]

    forgot = await client.post("/api/v1/auth/forgot-password", json={"email": "verify@example.com"})
    missing = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "missing@example.com"}
    )
    assert forgot.status_code == missing.status_code == 202
    assert forgot.json() == missing.json()
    async with app.state.container.sessions() as session:
        outbox = await session.scalar(
            select(EmailOutboxModel)
            .where(EmailOutboxModel.template == "reset_password")
            .order_by(EmailOutboxModel.created_at.desc())
        )
        reset_token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
        old_reset_token = reset_token

    second_forgot = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "verify@example.com"}
    )
    assert second_forgot.status_code == 202
    async with app.state.container.sessions() as session:
        outbox = await session.scalar(
            select(EmailOutboxModel)
            .where(EmailOutboxModel.template == "reset_password")
            .order_by(EmailOutboxModel.created_at.desc())
        )
        reset_token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
    old_reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": old_reset_token, "new_password": "rejected-long-password"},
    )
    assert old_reset.status_code == 400

    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "replacement-long-password"},
    )
    assert reset.status_code == 204
    reset_replay = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "another-long-password"},
    )
    assert reset_replay.status_code == 400
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_access}"})
    ).status_code == 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    ).status_code == 401


@pytest.mark.asyncio
async def test_login_attempts_are_rate_limited_by_shared_database_state(client, app):
    for _ in range(app.state.container.settings.login_rate_limit_attempts):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "unknown-rate@example.com", "password": "wrong-long-password"},
        )
        assert response.status_code == 401
    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "unknown-rate@example.com", "password": "wrong-long-password"},
    )
    assert blocked.status_code == 429
    async with app.state.container.sessions() as session:
        rows = (await session.scalars(select(AuthRateLimitModel))).all()
        assert len(rows) == 2
        assert any(row.blocked_until is not None for row in rows)


@pytest.mark.asyncio
async def test_ip_block_does_not_strand_email_login_reservations(client, app):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "allowed-after-ip-block@example.com", "password": "a-long-test-password"},
    )
    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(
                UserModel.email_normalized == "allowed-after-ip-block@example.com"
            )
        )
        assert user is not None
        user.email_verified_at = datetime.now(UTC)
        await session.commit()

    settings = app.state.container.settings
    for index in range(settings.login_rate_limit_attempts):
        async with app.state.container.sessions() as session:
            with pytest.raises(AuthenticationError):
                await AuthService(session, settings).login(
                    f"distinct-{index}@example.com", "wrong-long-password", "test", "192.0.2.10"
                )

    for index in range(5):
        async with app.state.container.sessions() as session:
            with pytest.raises(RateLimited):
                await AuthService(session, settings).login(
                    f"fresh-{index}@example.com", "wrong-long-password", "test", "192.0.2.10"
                )

    async with app.state.container.sessions() as session:
        rows = (await session.scalars(select(AuthRateLimitModel))).all()
        assert len(rows) == settings.login_rate_limit_attempts + 1
        assert all(row.in_flight_count == 0 for row in rows)

    async with app.state.container.sessions() as session:
        tokens = await AuthService(session, settings).login(
            "allowed-after-ip-block@example.com",
            "a-long-test-password",
            "test",
            "192.0.2.20",
        )
        assert tokens.access_token


@pytest.mark.asyncio
async def test_mfa_enrollment_recovery_login_step_up_and_disable(client, app):
    registered = await client.post(
        "/api/v1/auth/register",
        json={"email": "mfa-user@example.com", "password": "a-long-test-password"},
    )
    assert registered.status_code == 201
    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == "mfa-user@example.com")
        )
        assert user is not None
        user.email_verified_at = datetime.now(UTC)
        await session.commit()

    initial_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "mfa-user@example.com", "password": "a-long-test-password"},
    )
    assert initial_login.status_code == 200
    initial_tokens = initial_login.json()
    auth_headers = {"Authorization": f"Bearer {initial_tokens['access_token']}"}
    enrollment = await client.post("/api/v1/auth/mfa/enroll", headers=auth_headers)
    assert enrollment.status_code == 200
    secret = enrollment.json()["secret"]
    code = generate_totp(secret)
    confirmed = await client.post(
        "/api/v1/auth/mfa/confirm", headers=auth_headers, json={"code": code}
    )
    assert confirmed.status_code == 200
    recovery_codes = confirmed.json()["recovery_codes"]
    assert len(recovery_codes) == 10
    assert (await client.get("/api/v1/auth/me", headers=auth_headers)).status_code == 401
    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == "mfa-user@example.com")
        )
        assert user.mfa_enabled is True
        assert user.mfa_secret_encrypted != secret.encode()

    no_code = await client.post(
        "/api/v1/auth/login",
        json={"email": "mfa-user@example.com", "password": "a-long-test-password"},
    )
    replayed_code = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "mfa-user@example.com",
            "password": "a-long-test-password",
            "mfa_code": code,
        },
    )
    assert no_code.status_code == replayed_code.status_code == 401

    recovery_login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "mfa-user@example.com",
            "password": "a-long-test-password",
            "mfa_code": recovery_codes[0],
        },
    )
    assert recovery_login.status_code == 200
    recovery_headers = {"Authorization": f"Bearer {recovery_login.json()['access_token']}"}
    step_code = generate_totp(secret, timestamp=int(datetime.now(UTC).timestamp()) + 30)
    step_up = await client.post(
        "/api/v1/auth/mfa/step-up", headers=recovery_headers, json={"code": step_code}
    )
    assert step_up.status_code == 200
    assert step_up.json()["valid_for_seconds"] == 300
    business = await client.post(
        "/api/v1/businesses",
        headers=recovery_headers,
        json={"name": "MFA Enabled Ltd", "timezone": "UTC", "currency": "VND"},
    )
    assert business.status_code == 201
    business_headers = {
        **recovery_headers,
        "X-Business-ID": business.json()["business_id"],
    }
    default_mode = await client.get("/api/v1/automation/settings", headers=business_headers)
    assert default_mode.json()["mode"] == "HUMAN_IN_THE_LOOP"
    no_consent = await client.put(
        "/api/v1/automation/settings",
        headers=business_headers,
        json={"mode": "FULL_AUTO", "consent_confirmed": False},
    )
    assert no_consent.status_code == 422
    selected_auto = await client.put(
        "/api/v1/automation/settings",
        headers=business_headers,
        json={"mode": "FULL_AUTO", "consent_confirmed": True},
    )
    assert selected_auto.status_code == 200
    assert selected_auto.json()["capability_status"] == "pending_policy"
    assert selected_auto.json()["auto_post_enabled"] is False
    async with app.state.container.sessions() as session:
        auth_session = await session.scalar(
            select(SessionModel)
            .where(SessionModel.user_id == user.id, SessionModel.mfa_verified_at.is_not(None))
            .order_by(SessionModel.created_at.desc())
        )
        auth_session.mfa_verified_at = datetime.now(UTC) - timedelta(minutes=10)
        await session.commit()
    expired_step_up = await client.put(
        "/api/v1/automation/settings",
        headers=business_headers,
        json={"mode": "FULL_AUTO", "consent_confirmed": True},
    )
    assert expired_step_up.status_code == 403
    selected_manual = await client.put(
        "/api/v1/automation/settings",
        headers=business_headers,
        json={"mode": "HUMAN_IN_THE_LOOP"},
    )
    assert selected_manual.status_code == 200

    disable = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=recovery_headers,
        json={"password": "a-long-test-password", "code": recovery_codes[1]},
    )
    assert disable.status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=auth_headers)).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=recovery_headers)).status_code == 401


@pytest.mark.asyncio
async def test_expired_verification_and_reset_tokens_are_rejected(client, app):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "expired-token@example.com", "password": "initial-long-password"},
    )
    async with app.state.container.sessions() as session:
        token_row = await session.scalar(
            select(OneTimeTokenModel).where(OneTimeTokenModel.purpose == "email_verification")
        )
        outbox = await session.scalar(
            select(EmailOutboxModel).where(EmailOutboxModel.template == "verify_email")
        )
        expired_verify_token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
        await session.execute(
            update(OneTimeTokenModel)
            .where(OneTimeTokenModel.id == token_row.id)
            .values(expires_at=datetime(2020, 1, 1, tzinfo=UTC))
        )
        await session.commit()
    verify = await client.post("/api/v1/auth/verify-email", json={"token": expired_verify_token})
    assert verify.status_code == 400

    forgot = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "expired-token@example.com"}
    )
    assert forgot.status_code == 202
    async with app.state.container.sessions() as session:
        token_row = await session.scalar(
            select(OneTimeTokenModel)
            .where(OneTimeTokenModel.purpose == "password_reset")
            .order_by(OneTimeTokenModel.created_at.desc())
        )
        outbox = await session.scalar(
            select(EmailOutboxModel)
            .where(EmailOutboxModel.template == "reset_password")
            .order_by(EmailOutboxModel.created_at.desc())
        )
        token = decrypt_outbox_payload(
            outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
        await session.execute(
            update(OneTimeTokenModel)
            .where(OneTimeTokenModel.id == token_row.id)
            .values(expires_at=datetime(2020, 1, 1, tzinfo=UTC))
        )
        await session.commit()
    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "replacement-long-password"},
    )
    assert reset.status_code == 400


@pytest.mark.asyncio
async def test_outbound_auth_email_requests_are_rate_limited(client, app):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "mail-limit@example.com", "password": "initial-long-password"},
    )
    responses = [
        await client.post("/api/v1/auth/forgot-password", json={"email": "mail-limit@example.com"})
        for _ in range(4)
    ]
    assert all(response.status_code == 202 for response in responses)
    async with app.state.container.sessions() as session:
        reset_emails = (
            await session.scalars(
                select(EmailOutboxModel).where(EmailOutboxModel.template == "reset_password")
            )
        ).all()
        assert len(reset_emails) == app.state.container.settings.login_rate_limit_attempts


@pytest.mark.asyncio
async def test_production_refresh_cookie_is_secure_and_requires_csrf(client, app):
    email = "cookie-user@example.com"
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password"},
    )
    async with app.state.container.sessions() as session:
        user = await session.scalar(select(UserModel).where(UserModel.email_normalized == email))
        user.email_verified_at = datetime.now(UTC)
        await session.commit()

    app.state.container.settings = app.state.container.settings.model_copy(
        update={
            "environment": "production",
            "csrf_secret_key": SecretStr("test-csrf-signing-secret-with-at-least-32-chars"),
        }
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="https://test",
        headers={"X-API-Key": "test-api-key-with-at-least-24-characters"},
    ) as secure_client:
        login = await secure_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "a-long-test-password"},
        )
        assert login.status_code == 200
        assert "refresh_token" not in login.json()
        cookies = login.headers.get_list("set-cookie")
        refresh_cookie = next(value for value in cookies if value.startswith("refresh_token="))
        assert "httponly" in refresh_cookie.casefold()
        assert "secure" in refresh_cookie.casefold()
        assert "samesite=strict" in refresh_cookie.casefold()
        csrf = secure_client.cookies.get("csrf_token")
        assert csrf

        denied = await secure_client.post("/api/v1/auth/refresh", json={})
        assert denied.status_code == 403
        refreshed = await secure_client.post(
            "/api/v1/auth/refresh", json={}, headers={"X-CSRF-Token": csrf}
        )
        assert refreshed.status_code == 200
        assert "refresh_token" not in refreshed.json()
        csrf = secure_client.cookies.get("csrf_token")
        logged_out = await secure_client.post(
            "/api/v1/auth/logout", json={}, headers={"X-CSRF-Token": csrf}
        )
        assert logged_out.status_code == 204
