from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from test_business_api import verified_login

from finpilot_ai_backend.infrastructure.database.accounting_models import AccountingAccountModel
from finpilot_ai_backend.infrastructure.database.models import (
    AccountingCatalogVersionModel,
    AccountingConfigurationModel,
    FiscalPeriodModel,
    UserBusinessAccessModel,
    UserModel,
)


@pytest.mark.asyncio
async def test_journal_api_enforces_role_membership_and_business_scoped_ids(client, app):
    owner_tokens = await verified_login(client, app, f"owner-{uuid4().hex}@example.com")
    owner_headers = {"Authorization": f"Bearer {owner_tokens['access_token']}"}
    businesses = []
    for name in ("P04 first tenant", "P04 second tenant"):
        response = await client.post(
            "/api/v1/businesses",
            headers=owner_headers,
            json={"name": name, "timezone": "UTC", "currency": "VND"},
        )
        assert response.status_code == 201
        businesses.append(response.json()["business_id"])
    staff_email = f"staff-{uuid4().hex}@example.com"
    staff_tokens = await verified_login(client, app, staff_email)
    chief_tokens = await verified_login(client, app, f"chief-{uuid4().hex}@example.com")
    async with app.state.container.sessions() as session:
        staff = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == staff_email)
        )
        assert staff is not None
        chief = await session.get(UserModel, UUID(chief_tokens["user_id"]))
        assert chief is not None
        now = datetime.now(UTC)
        session.add_all(
            UserBusinessAccessModel(
                id=uuid4(),
                user_id=staff.id,
                business_id=UUID(business_id),
                role="accounting_staff",
                created_at=now,
            )
            for business_id in businesses
        )
        session.add_all(
            UserBusinessAccessModel(
                id=uuid4(),
                user_id=chief.id,
                business_id=UUID(business_id),
                role="chief_accountant",
                created_at=now,
            )
            for business_id in businesses
        )
        fixture = {}
        for business_id in businesses:
            business_uuid = UUID(business_id)
            chart_id, report_id, config_id, period_id = uuid4(), uuid4(), uuid4(), uuid4()
            debit_id, credit_id = uuid4(), uuid4()
            regime = f"PENDING_{uuid4().hex}"
            session.add_all(
                [
                    AccountingCatalogVersionModel(
                        id=chart_id,
                        catalog_type="CHART_OF_ACCOUNTS",
                        jurisdiction="VN",
                        regime_code=regime,
                        version=1,
                        approval_status="PENDING_BUSINESS_APPROVAL",
                        schema_json="{}",
                        created_at=now,
                    ),
                    AccountingCatalogVersionModel(
                        id=report_id,
                        catalog_type="REPORT_TEMPLATES",
                        jurisdiction="VN",
                        regime_code=regime,
                        version=1,
                        approval_status="PENDING_BUSINESS_APPROVAL",
                        schema_json="{}",
                        created_at=now,
                    ),
                ]
            )
            await session.flush()
            session.add(
                AccountingConfigurationModel(
                    id=config_id,
                    business_id=business_uuid,
                    version=1,
                    status="DRAFT",
                    approval_status="PENDING_BUSINESS_APPROVAL",
                    jurisdiction="VN",
                    regime_code=regime,
                    chart_of_accounts_version_id=chart_id,
                    report_template_version_id=report_id,
                    base_currency="VND",
                    currency_scale=2,
                    rounding_rule_code=None,
                    rounding_approval_status="PENDING_BUSINESS_APPROVAL",
                    fiscal_year_start_month=None,
                    fiscal_year_start_day=None,
                    effective_from=None,
                    approved_by_user_id=None,
                    approved_at=None,
                    created_at=now,
                )
            )
            await session.flush()
            session.add(
                FiscalPeriodModel(
                    id=period_id,
                    business_id=business_uuid,
                    configuration_id=config_id,
                    code=f"TEST-{business_uuid.hex[:8]}",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                    status="OPEN",
                    locked_at=None,
                    created_at=now,
                )
            )
            session.add_all(
                [
                    AccountingAccountModel(
                        id=debit_id,
                        catalog_version_id=chart_id,
                        code="SYNTH-D",
                        name="Test debit",
                        is_active=True,
                        attributes_json="{}",
                        created_at=now,
                    ),
                    AccountingAccountModel(
                        id=credit_id,
                        catalog_version_id=chart_id,
                        code="SYNTH-C",
                        name="Test credit",
                        is_active=True,
                        attributes_json="{}",
                        created_at=now,
                    ),
                ]
            )
            fixture[business_id] = (config_id, period_id, debit_id, credit_id)
        await session.commit()

    staff_headers = {
        "Authorization": f"Bearer {staff_tokens['access_token']}",
        "X-Business-ID": businesses[0],
    }
    config_id, period_id, debit_id, credit_id = fixture[businesses[0]]
    created = await client.post(
        "/api/v1/journal-entries",
        headers=staff_headers,
        json={
            "configuration_id": str(config_id),
            "fiscal_period_id": str(period_id),
            "accounting_date": "2026-10-01",
            "memo": "Draft only",
            "lines": [
                {"account_id": str(debit_id), "debit": "20.10", "credit": "0"},
                {"account_id": str(credit_id), "debit": "0", "credit": "20.10"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    entry_id = created.json()["id"]

    other_tenant_headers = {**staff_headers, "X-Business-ID": businesses[1]}
    cross_tenant = await client.get(
        f"/api/v1/journal-entries/{entry_id}", headers=other_tenant_headers
    )
    assert cross_tenant.status_code == 404

    owner_other_role = {**owner_headers, "X-Business-ID": businesses[0]}
    owner_create = await client.post(
        "/api/v1/journal-entries",
        headers=owner_other_role,
        json={
            "configuration_id": str(config_id),
            "fiscal_period_id": str(period_id),
            "accounting_date": "2026-10-01",
            "memo": "Owner denied",
            "lines": [
                {"account_id": str(debit_id), "debit": "1", "credit": "0"},
                {"account_id": str(credit_id), "debit": "0", "credit": "1"},
            ],
        },
    )
    assert owner_create.status_code == 403

    staff_approval = await client.post(
        f"/api/v1/journal-entries/{entry_id}/approve",
        headers=staff_headers,
        json={"expected_version": 2},
    )
    assert staff_approval.status_code == 403

    submitted = await client.post(
        f"/api/v1/journal-entries/{entry_id}/submit?expected_version=1",
        headers=staff_headers,
    )
    assert submitted.status_code == 200, submitted.text
    chief_headers = {
        "Authorization": f"Bearer {chief_tokens['access_token']}",
        "X-Business-ID": businesses[0],
    }
    approved = await client.post(
        f"/api/v1/journal-entries/{entry_id}/approve",
        headers=chief_headers,
        json={"expected_version": 2, "approval_reference": "reviewed by chief"},
    )
    assert approved.status_code == 200, approved.text
    pending_gate = await client.post(
        f"/api/v1/journal-entries/{entry_id}/post",
        headers={**chief_headers, "Idempotency-Key": f"pending-{uuid4().hex}"},
    )
    assert pending_gate.status_code == 409
    assert "G1/G2" in pending_gate.json()["error"]["message"]
