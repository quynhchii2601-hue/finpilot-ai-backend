from fastapi import APIRouter, Request

from finpilot_ai_backend.application.ai import CompleteText, ExtractText
from finpilot_ai_backend.presentation.api.dependencies import ContainerDependency
from finpilot_ai_backend.presentation.api.image_input import SUPPORTED_IMAGES, read_image
from finpilot_ai_backend.presentation.api.v0.schemas import (
    CompletionRequest,
    LLMResponse,
    OCRResponse,
)

router = APIRouter(tags=["AI"])


@router.post("/llm/completions", response_model=LLMResponse)
async def complete_text(payload: CompletionRequest, container: ContainerDependency):
    return await CompleteText(container.llm).execute(payload.prompt)


@router.post(
    "/ocr/extractions",
    response_model=OCRResponse,
    summary="Transcribe an image (raw binary body, not multipart)",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in SUPPORTED_IMAGES
            },
        }
    },
)
async def extract_text(request: Request, container: ContainerDependency):
    image, media_type = await read_image(request, container.settings.ocr_max_image_bytes)
    return await ExtractText(container.ocr).execute(image, media_type)
