from finpilot_ai_backend.application.ports.llm import LLMService
from finpilot_ai_backend.infrastructure.ai.llm.providers.openrouter import OpenRouterLLMService
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient
from finpilot_ai_backend.infrastructure.config import Settings


def create_llm_service(settings: Settings, openrouter: OpenRouterClient) -> LLMService:
    """Select an LLM adapter independently of OCR provider selection."""
    if settings.llm_provider == "openrouter":
        return OpenRouterLLMService(openrouter, settings.llm_model)
    raise ValueError("Unsupported LLM provider.")
