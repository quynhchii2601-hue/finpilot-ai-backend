from fastapi import APIRouter

from finpilot_ai_backend.presentation.api import health
from finpilot_ai_backend.presentation.api.v1 import (
    accounting,
    accounting_config,
    auth,
    automation,
    businesses,
    documents,
    onboarding,
    opening_balances,
)

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(accounting_config.router)
router.include_router(accounting.router)
router.include_router(businesses.router)
router.include_router(businesses.invitation_router)
router.include_router(onboarding.router)
router.include_router(opening_balances.router)
router.include_router(automation.router)
router.include_router(documents.router)
