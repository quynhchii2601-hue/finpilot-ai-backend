from abc import ABC, abstractmethod
from dataclasses import dataclass

from finpilot_ai_backend.application.ports.ai import AIResult


@dataclass(frozen=True, slots=True)
class OCRResult(AIResult):
    """Normalized OCR output, independent of document/vision provider response shapes."""

    # Dedicated OCR providers may not expose a model or token usage.
    model: str | None = None


class OCRService(ABC):
    @abstractmethod
    async def extract(self, image: bytes, media_type: str) -> OCRResult:
        """Transcribe an image and return OCRResult, never a raw provider response."""
        ...
