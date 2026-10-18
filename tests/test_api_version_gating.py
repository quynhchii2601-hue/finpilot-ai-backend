import httpx
import pytest
from pydantic import ValidationError

from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.main import create_app


async def test_production_exposes_versioned_health_without_demo_routes(app):
    production_settings = app.state.container.settings.model_copy(
        update={"environment": "production"}
    )
    production_app = create_app(production_settings)
    async with production_app.router.lifespan_context(production_app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=production_app),
            base_url="http://test",
        ) as client:
            assert (await client.get("/api/v1/health/live")).json() == {"status": "ok"}
            assert (await client.get("/api/v0/health/live")).status_code == 404
            assert (await client.get("/api/v0/transactions")).status_code == 404
            assert (
                await client.post("/api/v0/llm/completions", json={"prompt": "secret"})
            ).status_code == 404
            assert production_app.openapi_url is None
            assert production_app.docs_url is None


async def test_development_exposes_both_versioned_and_demo_health(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        assert (await client.get("/api/v1/health/live")).status_code == 200
        assert (await client.get("/api/v0/health/live")).status_code == 200


async def test_unhandled_error_keeps_request_id_in_header_and_error_envelope(app):
    async def fail_request():
        raise RuntimeError("private failure detail")

    app.add_api_route("/api/v1/test/unhandled-error", fail_request, methods=["GET"])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/v1/test/unhandled-error")

    assert response.status_code == 500
    assert response.headers["x-request-id"] == response.json()["error"]["request_id"]
    assert "private failure detail" not in response.text


async def test_cors_allows_future_versioned_session_and_idempotency_headers(app):
    session_app = create_app(
        app.state.container.settings.model_copy(update={"cors_origins": ["http://localhost:3000"]})
    )
    async with session_app.router.lifespan_context(session_app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=session_app),
            base_url="http://test",
        ) as client:
            response = await client.options(
                "/api/v1/businesses/current",
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "PATCH",
                    "Access-Control-Request-Headers": "content-type,x-csrf-token,idempotency-key",
                },
            )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "PATCH" in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-csrf-token" in allowed_headers
    assert "idempotency-key" in allowed_headers
    assert "authorization" in allowed_headers
    assert "delete" in response.headers["access-control-allow-methods"].lower()


def test_cors_rejects_wildcard_when_credentials_are_supported():
    with pytest.raises(ValidationError, match="explicit origins"):
        Settings.model_validate({"cors_origins": ["*"]})
