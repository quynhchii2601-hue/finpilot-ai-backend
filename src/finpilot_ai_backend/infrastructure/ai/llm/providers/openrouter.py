from finpilot_ai_backend.application.ports.llm import LLMResult, LLMService
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient


class OpenRouterLLMService(LLMService):
    def __init__(self, client: OpenRouterClient, model: str) -> None:
        self._client = client
        self._model = model

    async def complete(self, prompt: str) -> LLMResult:
        completion = await self._client.complete(
            model=self._model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are FinPilot, a financial information assistant. "
                        "State uncertainty and never claim to have executed financial actions."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        )
        return LLMResult(
            text=completion.text,
            provider="openrouter",
            model=completion.model,
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
        )
