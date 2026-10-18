from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from finpilot_ai_backend.bootstrap import build_lifespan
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.presentation.api.errors import register_error_handlers
from finpilot_ai_backend.presentation.api.v0.router import router as v0_router
from finpilot_ai_backend.presentation.api.v1.router import router as v1_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=build_lifespan(settings),
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.environment != "production" else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-API-Key",
            "X-CSRF-Token",
            "X-Request-ID",
        ],
        allow_credentials=True,
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    register_error_handlers(app)
    app.include_router(v1_router)
    # V0 is the shared-key demo API. Never expose it from the production app:
    # it has no account or business ownership boundary.
    if settings.environment != "production":
        app.include_router(v0_router)
    return app
