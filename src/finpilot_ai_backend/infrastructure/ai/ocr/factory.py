from finpilot_ai_backend.application.ports.ocr import OCRService
from finpilot_ai_backend.infrastructure.ai.ocr.providers.openrouter import OpenRouterOCRService
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient
from finpilot_ai_backend.infrastructure.config import Settings


def create_ocr_service(settings: Settings, openrouter: OpenRouterClient) -> OCRService:
    """Select an OCR adapter; future providers can have their own constructor/credentials."""
    if settings.ocr_provider == "openrouter":
        return OpenRouterOCRService(openrouter, settings.ocr_model)
    raise ValueError("Unsupported OCR provider.")
