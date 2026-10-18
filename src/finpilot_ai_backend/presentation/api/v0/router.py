from fastapi import APIRouter, Depends

from finpilot_ai_backend.presentation.api.dependencies import require_api_key
from finpilot_ai_backend.presentation.api.v0 import ai, health, transactions

router = APIRouter(prefix="/api/v0")
router.include_router(health.router)
router.include_router(transactions.router, dependencies=[Depends(require_api_key)])
router.include_router(ai.router, dependencies=[Depends(require_api_key)])
