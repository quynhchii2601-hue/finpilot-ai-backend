from abc import ABC, abstractmethod
from dataclasses import dataclass

from finpilot_ai_backend.application.ports.ai import AIResult


@dataclass(frozen=True, slots=True)
class LLMResult(AIResult):
    """Normalized text completion output; a model identifier is required."""

    model: str

    def __post_init__(self) -> None:
        AIResult.__post_init__(self)
        if self.model is None:
            raise ValueError("LLM result requires a model identifier.")


class LLMService(ABC):
    @abstractmethod
    async def complete(self, prompt: str) -> LLMResult:
        """Complete a prompt and return LLMResult, never a raw provider response."""
        ...
