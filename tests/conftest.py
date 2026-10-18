import io

import httpx
import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image
from sqlalchemy import event

from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.database.models import Base
from finpilot_ai_backend.main import create_app

API_KEY = "test-api-key-with-at-least-24-characters"


@pytest.fixture
async def app(tmp_path, monkeypatch):
    # Neither developer .env files nor process environment may redirect test traffic.
    for field in Settings.model_fields:
        monkeypatch.delenv(field.upper(), raising=False)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    settings = Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        demo_api_key=API_KEY,
        openrouter_api_key=None,
        jwt_private_key=private_pem,
        jwt_public_key=public_pem,
        email_outbox_encryption_key=Fernet.generate_key().decode(),
        mfa_encryption_key=Fernet.generate_key().decode(),
        login_rate_limit_hmac_key="test-only-rate-limit-hmac-key-with-32-chars",
        login_rate_limit_attempts=3,
        ocr_max_image_bytes=1024,
    )

    application = create_app(settings)
    async with application.router.lifespan_context(application):

        @event.listens_for(application.state.container.engine.sync_engine, "connect")
        def enable_sqlite_foreign_keys(connection, _record):
            if settings.database_url.startswith("sqlite"):
                cursor = connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        async with application.state.container.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield application


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": API_KEY},
    ) as http:
        yield http


@pytest.fixture
def application(app):
    return app


@pytest.fixture
def png_image():
    output = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(output, format="PNG")
    return output.getvalue()
