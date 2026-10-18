from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from finpilot_ai_backend.infrastructure.database.models import (
    EmailOutboxModel,
    UserModel,
)
from finpilot_ai_backend.infrastructure.security import decrypt_outbox_payload


@pytest.mark.asyncio
async def test_company_supports_multiple_roles_and_scopes_member_actions(client, app):
    owner_tokens = await verified_login(client, app, "business-owner@example.com")
    created = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {owner_tokens['access_token']}"},
        json={
            "name": "Northwind Ltd",
            "timezone": "Asia/Ho_Chi_Minh",
            "currency": "VND",
        },
    )
    assert created.status_code == 201, created.text
    business_id = created.json()["business_id"]
    second_company = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {owner_tokens['access_token']}"},
        json={
            "name": "Contoso Ltd",
            "timezone": "Asia/Ho_Chi_Minh",
            "currency": "VND",
        },
    )
    assert second_company.status_code == 201
    second_business_id = second_company.json()["business_id"]
    headers = {
        "Authorization": f"Bearer {owner_tokens['access_token']}",
        "X-Business-ID": business_id,
    }

    current = await client.get("/api/v1/businesses/current", headers=headers)
    assert current.status_code == 200
    assert current.json()["role"] == "business_owner"
    onboarding = await client.get("/api/v1/onboarding/status", headers=headers)
    assert onboarding.status_code == 200
    assert onboarding.json()["status"] == "in_progress"
    assert onboarding.json()["draft"] == {}
    profile_draft = await client.put(
        "/api/v1/onboarding/draft",
        headers=headers,
        json={"step": "business_profile", "data": {"industry": "retail"}, "expected_version": 0},
    )
    assert profile_draft.status_code == 200
    assert profile_draft.json()["draft"]["business_profile"]["industry"] == "retail"
    for secret_field in ("api_key", "refresh_token", "mfa_secret", "password_hash", "apiKey"):
        secret_draft = await client.put(
            "/api/v1/onboarding/draft",
            headers=headers,
            json={
                "step": "business_profile",
                "data": {secret_field: "do-not-store"},
                "expected_version": 1,
            },
        )
        assert secret_draft.status_code == 422
    automation = await client.get("/api/v1/automation/settings", headers=headers)
    assert automation.status_code == 200
    assert automation.json()["mode"] == "HUMAN_IN_THE_LOOP"
    assert automation.json()["auto_post_enabled"] is False
    premature_auto = await client.put(
        "/api/v1/automation/settings",
        headers=headers,
        json={"mode": "FULL_AUTO", "consent_confirmed": True},
    )
    assert premature_auto.status_code == 403
    whitespace_name = await client.patch(
        "/api/v1/businesses/current", headers=headers, json={"name": "   "}
    )
    assert whitespace_name.status_code == 422
    updated = await client.patch(
        "/api/v1/businesses/current", headers=headers, json={"name": "  Northwind Updated  "}
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Northwind Updated"

    invitations = {}
    for email, role in [
        ("chief@example.com", "chief_accountant"),
        ("staff@example.com", "accounting_staff"),
    ]:
        response = await client.post(
            "/api/v1/businesses/current/member-invitations",
            headers=headers,
            json={"email": email, "role": role},
        )
        assert response.status_code == 202
        invitations[email] = role
        duplicate = await client.post(
            "/api/v1/businesses/current/member-invitations",
            headers=headers,
            json={"email": email, "role": role},
        )
        assert duplicate.status_code == 409
        await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "a-long-test-password"},
        )
        async with app.state.container.sessions() as session:
            member = await session.scalar(
                select(UserModel).where(UserModel.email_normalized == email)
            )
            member.email_verified_at = datetime.now(UTC)
            await session.commit()

    async with app.state.container.sessions() as session:
        outboxes = (
            await session.scalars(
                select(EmailOutboxModel)
                .where(EmailOutboxModel.template == "business_invitation")
                .order_by(EmailOutboxModel.created_at)
            )
        ).all()
        invite_tokens = {
            outbox.recipient_email: decrypt_outbox_payload(
                outbox.payload_encrypted,
                app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
            )["token"]
            for outbox in outboxes
        }

    wrong_account = await client.post(
        "/api/v1/business-invitations/accept",
        headers={"Authorization": f"Bearer {owner_tokens['access_token']}"},
        json={"token": invite_tokens["staff@example.com"]},
    )
    assert wrong_account.status_code == 400

    member_tokens = {}
    for email, role in invitations.items():
        tokens = await verified_login(client, app, email)
        member_tokens[email] = tokens
        accepted = await client.post(
            "/api/v1/business-invitations/accept",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
            json={"token": invite_tokens[email]},
        )
        assert accepted.status_code == 201
        assert accepted.json()["role"] == role
        if email == "staff@example.com":
            replay = await client.post(
                "/api/v1/business-invitations/accept",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
                json={"token": invite_tokens[email]},
            )
            assert replay.status_code == 400

    members = await client.get("/api/v1/businesses/current/members", headers=headers)
    assert members.status_code == 200
    assert {item["role"] for item in members.json()} == {
        "business_owner",
        "chief_accountant",
        "accounting_staff",
    }
    chief_headers = {
        "Authorization": f"Bearer {member_tokens['chief@example.com']['access_token']}",
        "X-Business-ID": business_id,
    }
    chief_draft = await client.put(
        "/api/v1/onboarding/draft",
        headers=chief_headers,
        json={
            "step": "accounting_configuration",
            "data": {"decision_status": "pending"},
            "expected_version": 1,
        },
    )
    assert chief_draft.status_code == 200
    staff_draft = await client.put(
        "/api/v1/onboarding/draft",
        headers={
            "Authorization": f"Bearer {member_tokens['staff@example.com']['access_token']}",
            "X-Business-ID": business_id,
        },
        json={
            "step": "accounting_configuration",
            "data": {"decision_status": "pending"},
            "expected_version": 0,
        },
    )
    assert staff_draft.status_code == 403

    staff_tokens = await client.post(
        "/api/v1/auth/login",
        json={"email": "staff@example.com", "password": "a-long-test-password"},
    )
    staff_headers = {
        "Authorization": f"Bearer {staff_tokens.json()['access_token']}",
        "X-Business-ID": business_id,
    }
    denied = await client.get("/api/v1/businesses/current/members", headers=staff_headers)
    assert denied.status_code == 403
    foreign = await client.get(
        "/api/v1/businesses/current", headers={**staff_headers, "X-Business-ID": str(uuid4())}
    )
    assert foreign.status_code == 404
    other_company = await client.get(
        "/api/v1/businesses/current",
        headers={**staff_headers, "X-Business-ID": second_business_id},
    )
    assert other_company.status_code == 404

    second_business_headers = {
        "Authorization": f"Bearer {owner_tokens['access_token']}",
        "X-Business-ID": second_business_id,
    }
    second_invite = await client.post(
        "/api/v1/businesses/current/member-invitations",
        headers=second_business_headers,
        json={"email": "chief@example.com", "role": "accounting_staff"},
    )
    assert second_invite.status_code == 202
    async with app.state.container.sessions() as session:
        second_outbox = await session.scalar(
            select(EmailOutboxModel)
            .where(
                EmailOutboxModel.template == "business_invitation",
                EmailOutboxModel.recipient_email == "chief@example.com",
            )
            .order_by(EmailOutboxModel.created_at.desc())
            .limit(1)
        )
        second_invite_token = decrypt_outbox_payload(
            second_outbox.payload_encrypted,
            app.state.container.settings.email_outbox_encryption_key.get_secret_value(),
        )["token"]
    second_accepted = await client.post(
        "/api/v1/business-invitations/accept",
        headers=chief_headers,
        json={"token": second_invite_token},
    )
    assert second_accepted.status_code == 201
    chief_first_business = await client.get("/api/v1/businesses/current", headers=chief_headers)
    chief_second_business = await client.get(
        "/api/v1/businesses/current",
        headers={**chief_headers, "X-Business-ID": second_business_id},
    )
    assert chief_first_business.json()["role"] == "chief_accountant"
    assert chief_second_business.json()["role"] == "accounting_staff"

    accounting_config = await client.put(
        "/api/v1/onboarding/accounting-configuration",
        headers=chief_headers,
        json={"expected_version": 0, "base_currency": "VND", "currency_scale": 0},
    )
    assert accounting_config.status_code == 200, accounting_config.text
    assert accounting_config.json()["approval_status"] == "PENDING_BUSINESS_APPROVAL"
    stale_config = await client.put(
        "/api/v1/onboarding/accounting-configuration",
        headers=chief_headers,
        json={"expected_version": 0, "base_currency": "VND", "currency_scale": 0},
    )
    assert stale_config.status_code == 409
    staff_config = await client.put(
        "/api/v1/onboarding/accounting-configuration",
        headers={**chief_headers, "X-Business-ID": second_business_id},
        json={"expected_version": 0, "base_currency": "VND", "currency_scale": 0},
    )
    assert staff_config.status_code == 403

    opening_csv = (
        b"account_code,description,debit,credit,currency\n"
        b"111,Cash,100,0,VND\n"
        b"411,Equity,0,100,VND\n"
    )
    opening = await client.post(
        "/api/v1/onboarding/opening-balances/import",
        headers=chief_headers,
        data={"scope_key": "initial-2026"},
        files={"file": ("opening.csv", opening_csv, "text/csv")},
    )
    assert opening.status_code == 201, opening.text
    assert opening.json()["status"] == "DRAFT"
    assert opening.json()["pending_checks"] == [
        "account_code_validation_pending_business_approval",
        "fiscal_period_validation_pending_configuration",
    ]
    batch_id = opening.json()["batch_id"]
    line_update = await client.put(
        f"/api/v1/onboarding/opening-balances/{batch_id}/lines",
        headers=chief_headers,
        json={
            "expected_version": 1,
            "lines": [
                {"account_code": "111", "debit": "100", "credit": "0"},
                {"account_code": "411", "debit": "0", "credit": "100"},
            ],
        },
    )
    assert line_update.status_code == 200
    assert line_update.json()["version"] == 2
    stale_update = await client.put(
        f"/api/v1/onboarding/opening-balances/{batch_id}/lines",
        headers=chief_headers,
        json={
            "expected_version": 1,
            "lines": [
                {"account_code": "111", "debit": "100", "credit": "0"},
                {"account_code": "411", "debit": "0", "credit": "100"},
            ],
        },
    )
    assert stale_update.status_code == 409
    wrong_business_openings = await client.get(
        "/api/v1/onboarding/opening-balances",
        headers={**chief_headers, "X-Business-ID": second_business_id},
    )
    assert wrong_business_openings.status_code == 200
    assert wrong_business_openings.json() == []
    zero = await client.post(
        "/api/v1/onboarding/opening-balances/zero-confirmation",
        headers=chief_headers,
        json={"scope_key": "no-opening-balances-2026"},
    )
    assert zero.status_code == 201
    assert zero.json()["status"] == "ZERO_PENDING_POSTING"
    assert zero.json()["pending_checks"] == ["ledger_posting_waits_for_p04"]

    last_owner = await client.patch(
        f"/api/v1/businesses/current/members/{owner_tokens['user_id']}",
        headers=headers,
        json={"role": "chief_accountant"},
    )
    assert last_owner.status_code == 409


@pytest.mark.asyncio
async def test_owner_can_revoke_pending_invitation(client, app):
    owner_tokens = await verified_login(client, app, "invitation-owner@example.com")
    created = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {owner_tokens['access_token']}"},
        json={"name": "Invite Revocation Ltd", "timezone": "UTC", "currency": "VND"},
    )
    business_id = created.json()["business_id"]
    headers = {
        "Authorization": f"Bearer {owner_tokens['access_token']}",
        "X-Business-ID": business_id,
    }
    invited = await client.post(
        "/api/v1/businesses/current/member-invitations",
        headers=headers,
        json={"email": "revoked-invitee@example.com", "role": "accounting_staff"},
    )
    assert invited.status_code == 202
    revoked = await client.delete(
        f"/api/v1/business-invitations/{invited.json()['invitation_id']}", headers=headers
    )
    assert revoked.status_code == 204


async def verified_login(client, app, email: str) -> dict[str, str]:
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
    response_data = response.json()
    response_data["user_id"] = str(user.id)
    return response_data
