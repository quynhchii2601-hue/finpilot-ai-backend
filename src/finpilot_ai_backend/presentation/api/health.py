import asyncio

from fastapi import APIRouter
from sqlalchemy import text

from finpilot_ai_backend.application.errors import ServiceUnavailable
from finpilot_ai_backend.presentation.api.dependencies import ContainerDependency

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def liveness():
    return {"status": "ok"}


@router.get("/ready")
async def readiness(container: ContainerDependency):
    try:
        async with asyncio.timeout(5), container.engine.connect() as connection:
            # Checks migrations too, even with an empty table.
            await connection.execute(text("SELECT id FROM transactions LIMIT 0"))
    except (OSError, TimeoutError):
        raise ServiceUnavailable("Database is unavailable.") from None
    return {"status": "ready"}
