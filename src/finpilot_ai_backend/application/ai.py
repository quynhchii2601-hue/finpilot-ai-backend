from finpilot_ai_backend.application.errors import AIProviderError
from finpilot_ai_backend.application.ports.llm import LLMResult, LLMService
from finpilot_ai_backend.application.ports.ocr import OCRResult, OCRService


class CompleteText:
    def __init__(self, service: LLMService) -> None:
        self._service = service

    async def execute(self, prompt: str) -> LLMResult:
        result = await self._service.complete(prompt)
        if not isinstance(result, LLMResult):
            raise AIProviderError("LLM provider returned an invalid result type.")
        return result


class ExtractText:
    def __init__(self, service: OCRService) -> None:
        self._service = service

    async def execute(self, image: bytes, media_type: str) -> OCRResult:
        # OCR produces a draft only. A separate confirmed use case creates financial records.
        result = await self._service.extract(image, media_type)
        if not isinstance(result, OCRResult):
            raise AIProviderError("OCR provider returned an invalid result type.")
        return result
