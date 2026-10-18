import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from conftest import API_KEY
from sqlalchemy import create_engine, delete, func, inspect, select, update
from sqlalchemy.exc import DBAPIError

from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import (
    Base,
    BusinessModel,
    SecurityAuditEventModel,
    TransactionModel,
    UserBusinessAccessModel,
    UserModel,
)
from finpilot_ai_backend.main import create_app


def test_migration_upgrade_matches_models_and_downgrades(tmp_path, monkeypatch):
    database = tmp_path / "migration.db"
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{database}")
    # Alembic constructs Settings internally; disable .env reads in this test too.
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    engine = create_engine(f"sqlite:///{database}")
    try:
        with engine.connect() as connection:
            assert "transactions" in inspect(connection).get_table_names()
            context = MigrationContext.configure(connection, opts={"compare_type": True})
            assert compare_metadata(context, Base.metadata) == []
            audit_table = SecurityAuditEventModel.__table__
            audit_id = uuid4()
            connection.execute(
                audit_table.insert().values(
                    id=audit_id,
                    event_type="login_failed",
                    request_id="test-request",
                    metadata_json="{}",
                    created_at=datetime.now().astimezone(),
                )
            )
            with pytest.raises(DBAPIError):
                connection.execute(
                    update(audit_table)
                    .where(audit_table.c.id == audit_id)
                    .values(event_type="tampered")
                )
            with pytest.raises(DBAPIError):
                connection.execute(delete(audit_table).where(audit_table.c.id == audit_id))
            now = datetime.now().astimezone()
            business_id = uuid4()
            connection.execute(
                BusinessModel.__table__.insert().values(
                    id=business_id,
                    name="Member test business",
                    timezone="Asia/Ho_Chi_Minh",
                    currency="VND",
                    created_at=now,
                    updated_at=now,
                )
            )
            user_ids = [uuid4(), uuid4(), uuid4()]
            for index, user_id in enumerate(user_ids):
                email = f"member-{index}@example.test"
                connection.execute(
                    UserModel.__table__.insert().values(
                        id=user_id,
                        email=email,
                        email_normalized=email,
                        password_hash="test-only-hash",
                        mfa_enabled=False,
                        created_at=now,
                        updated_at=now,
                    )
                )
            membership_table = UserBusinessAccessModel.__table__
            connection.execute(
                membership_table.insert(),
                [
                    {
                        "id": uuid4(),
                        "user_id": user_id,
                        "business_id": business_id,
                        "role": role,
                        "created_at": now,
                    }
                    for user_id, role in zip(
                        user_ids,
                        ["business_owner", "chief_accountant", "accounting_staff"],
                        strict=True,
                    )
                ],
            )
            assert (
                connection.scalar(
                    select(func.count())
                    .select_from(membership_table)
                    .where(membership_table.c.business_id == business_id)
                )
                == 3
            )
            with pytest.raises(DBAPIError):
                connection.execute(
                    membership_table.insert().values(
                        id=uuid4(),
                        user_id=uuid4(),
                        business_id=business_id,
                        role="unknown",
                        created_at=now,
                    )
                )
        command.downgrade(config, "base")
        with engine.connect() as connection:
            assert "transactions" not in inspect(connection).get_table_names()
    finally:
        engine.dispose()


async def test_postgres_exact_money_and_timezone_roundtrip():
    if not os.getenv("TEST_POSTGRES_URL"):
        if os.getenv("CI"):
            pytest.fail("CI must configure TEST_POSTGRES_URL; PostgreSQL tests cannot be skipped.")
        pytest.skip("Set TEST_POSTGRES_URL to a dedicated PostgreSQL database migrated to head")
    settings = Settings(
        _env_file=None,
        environment="test",
        database_url=os.environ["TEST_POSTGRES_URL"],
        demo_api_key=API_KEY,
        openrouter_api_key=None,
    )
    app = create_app(settings)
    identifier = None
    async with app.router.lifespan_context(app):
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://test",
                headers={"X-API-Key": API_KEY},
            ) as client:
                response = await client.post(
                    "/api/v0/transactions",
                    json={
                        "amount": "9999999999999999.9999",
                        "currency": "VND",
                        "kind": "expense",
                        "description": "Isolated pytest PostgreSQL roundtrip",
                        "occurred_at": "2026-10-17T12:30:00+07:00",
                    },
                )
                assert response.status_code == 201, response.text
                identifier = response.json()["id"]
                fetched = await client.get(f"/api/v0/transactions/{identifier}")
                assert fetched.status_code == 200
                assert Decimal(fetched.json()["amount"]) == Decimal("9999999999999999.9999")
                actual_time = datetime.fromisoformat(fetched.json()["occurred_at"])
                assert actual_time == datetime.fromisoformat("2026-10-17T12:30:00+07:00")
        finally:
            # Only remove the unique record created by this test; never drop existing tables.
            if identifier is not None:
                from uuid import UUID

                async with app.state.container.sessions() as session:
                    await session.execute(
                        delete(TransactionModel).where(TransactionModel.id == UUID(identifier)),
                    )
                    await session.commit()
