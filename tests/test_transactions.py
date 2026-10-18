from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from finpilot_ai_backend.domain.errors import DomainError
from finpilot_ai_backend.domain.transactions import Transaction, TransactionKind
from finpilot_ai_backend.infrastructure.database.unit_of_work import SQLAlchemyUnitOfWork


def transaction(**changes):
    value = Transaction(
        id=uuid4(),
        amount=Decimal("123.4567"),
        currency="VND",
        kind=TransactionKind.EXPENSE,
        description="Receipt",
        occurred_at=datetime(2026, 10, 17, tzinfo=UTC),
        created_at=datetime.now(UTC),
    )
    return replace(value, **changes)


@pytest.mark.parametrize(
    "amount",
    [
        "0",
        "-1",
        "1e16",
        "0.00001",
        "1e-100000",
        "NaN",
        "Infinity",
    ],
)
def test_domain_rejects_invalid_amount(amount):
    with pytest.raises(DomainError):
        transaction(amount=Decimal(amount))


@pytest.mark.parametrize("amount", ["0.0001", "123.4567", "9999999999999999.9999"])
def test_domain_preserves_decimal_precision(amount):
    assert transaction(amount=Decimal(amount)).amount == Decimal(amount)


@pytest.mark.parametrize("field", ["occurred_at", "created_at"])
def test_domain_rejects_naive_timestamps(field):
    with pytest.raises(DomainError, match="timezone"):
        transaction(**{field: datetime(2026, 10, 17)})


def payload(**changes):
    return {
        "amount": "123.4567",
        "currency": "VND",
        "kind": "expense",
        "description": "  Lunch  ",
        "occurred_at": "2026-10-17T12:30:00Z",
        **changes,
    }


async def test_create_read_and_paginate_real_database(client):
    first = await client.post("/api/v0/transactions", json=payload())
    assert first.status_code == 201, first.text
    created = first.json()
    assert created["amount"] == "123.4567"
    assert created["description"] == "Lunch"
    assert first.headers["X-Request-ID"]
    fetched = await client.get(f"/api/v0/transactions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == created
    second = await client.post("/api/v0/transactions", json=payload(amount="456"))
    page = await client.get("/api/v0/transactions?limit=1&offset=0")
    assert page.json()["items"][0]["id"] == second.json()["id"]
    next_page = await client.get("/api/v0/transactions?limit=1&offset=1")
    assert next_page.json()["items"][0]["id"] == created["id"]


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": 1.5},
        {"amount": True},
        {"amount": "0"},
        {"amount": "0.00001"},
        {"amount": "10000000000000000"},
        {"currency": "vnd"},
        {"kind": "transfer"},
        {"description": " "},
        {"occurred_at": "2026-10-17T12:30:00"},
        {"private": "secret"},
    ],
)
async def test_api_rejects_invalid_input_without_echoing_data(client, changes):
    response = await client.post("/api/v0/transactions", json=payload(**changes))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "secret" not in response.text
    assert (await client.get("/api/v0/transactions")).json()["items"] == []


async def test_missing_transaction_and_bad_pagination(client):
    response = await client.get(f"/api/v0/transactions/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    for query in ["limit=0", "limit=101", "offset=-1", "offset=10001"]:
        assert (await client.get(f"/api/v0/transactions?{query}")).status_code == 422


async def test_auth_and_public_liveness(client, app):
    for key in ["", "wrong-key", "unicode-秘密"]:
        # Header wire format is ASCII; a UTF-8 encoded wrong credential is still rejected.
        headers = {"X-API-Key": key.encode()}
        response = await client.get("/api/v0/transactions", headers=headers)
        assert response.status_code == 401
    assert (await client.get("/api/v0/health/live", headers={"X-API-Key": ""})).status_code == 200
    assert (await client.get("/api/v0/health/ready")).status_code == 200
    app.state.container.settings.demo_api_key = None
    assert (await client.get("/api/v0/transactions")).status_code == 503


@pytest.mark.parametrize("raise_error", [False, True])
async def test_unit_of_work_rolls_back_without_commit(app, raise_error):
    item = transaction()
    try:
        async with SQLAlchemyUnitOfWork(app.state.container.sessions) as uow:
            await uow.transactions.add(item)
            if raise_error:
                raise RuntimeError("abort")
    except RuntimeError:
        pass
    async with SQLAlchemyUnitOfWork(app.state.container.sessions) as uow:
        assert await uow.transactions.get(item.id) is None


async def test_readiness_reports_missing_migration_as_unavailable(client, app):
    async with app.state.container.engine.begin() as connection:
        await connection.execute(text("DROP TABLE transactions"))
    response = await client.get("/api/v0/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "SELECT" not in response.text
    assert (await client.get("/api/v0/health/live")).status_code == 200
