import asyncio
import base64
import json

import httpx
import pytest
from pydantic import SecretStr

from finpilot_ai_backend.application.errors import (
    AIProviderError,
    AIProviderTimeout,
    ServiceUnavailable,
)
from finpilot_ai_backend.application.ports.llm import LLMResult
from finpilot_ai_backend.application.ports.ocr import OCRResult, OCRService
from finpilot_ai_backend.infrastructure.ai.llm.providers.openrouter import OpenRouterLLMService
from finpilot_ai_backend.infrastructure.ai.ocr.providers.openrouter import OpenRouterOCRService
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient


def success(**changes):
    return {
        "choices": [{"finish_reason": "stop", "message": {"content": "Receipt 123"}}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 5},
        **changes,
    }


async def test_independent_models_and_multimodal_payload(png_image):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json=success())

    async with httpx.AsyncClient(
        base_url="https://openrouter.ai/api/v1/",
        transport=httpx.MockTransport(handle),
    ) as http:
        client = OpenRouterClient(http, SecretStr("test-secret"), 321, 2)
        result = await OpenRouterLLMService(client, "vendor/text-model").complete("Budget advice")
        ocr_result = await OpenRouterOCRService(client, "google/vision-model").extract(
            png_image,
            "image/png",
        )
    assert type(result) is LLMResult
    assert type(ocr_result) is OCRResult
    assert ocr_result.text == result.text == "Receipt 123"
    assert ocr_result.provider == result.provider == "openrouter"
    assert ocr_result.input_tokens == 20 and ocr_result.output_tokens == 5
    llm, ocr = [json.loads(request.content) for request in requests]
    assert llm["model"] == "vendor/text-model"
    assert llm["messages"][-1] == {"role": "user", "content": "Budget advice"}
    assert ocr["model"] == "google/vision-model"
    url = ocr["messages"][-1]["content"][-1]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")
    assert base64.b64decode(url.split(",", 1)[1]) == png_image
    assert all(request.url.path == "/api/v1/chat/completions" for request in requests)
    assert all(request.headers["authorization"] == "Bearer test-secret" for request in requests)
    assert llm["max_tokens"] == ocr["max_tokens"] == 321
    assert llm["stream"] is False
    assert result.input_tokens == 20 and result.output_tokens == 5


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"choices": []},
        {"choices": None},
        {"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]},
        {"choices": [{"finish_reason": "stop", "message": {"content": " "}}]},
        {"choices": [{"finish_reason": "stop", "message": {"content": []}}]},
    ],
)
async def test_incomplete_upstream_responses_are_rejected(response):
    async with httpx.AsyncClient(
        base_url="https://example.test/",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response)),
    ) as http:
        client = OpenRouterClient(http, SecretStr("secret"), 100, 1)
        with pytest.raises(AIProviderError, match="invalid or incomplete"):
            await client.complete(model="model", messages=[])


@pytest.mark.parametrize("failure", ["status", "timeout", "invalid_json"])
async def test_upstream_failures_are_sanitized(failure):
    def handle(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("private image and credentials", request=request)
        if failure == "status":
            return httpx.Response(429, text="private image and credentials")
        return httpx.Response(200, text="private image and credentials")

    async with httpx.AsyncClient(
        base_url="https://example.test/",
        transport=httpx.MockTransport(handle),
    ) as http:
        client = OpenRouterClient(http, SecretStr("private-secret"), 100, 1)
        expected = AIProviderTimeout if failure == "timeout" else AIProviderError
        with pytest.raises(expected) as error:
            await client.complete(model="model", messages=[])
        assert "private" not in str(error.value)


async def test_unconfigured_provider_never_sends_request():
    def unexpected_request(_):
        pytest.fail("Unconfigured provider must not send HTTP traffic")

    async with httpx.AsyncClient(
        base_url="https://example.test/",
        transport=httpx.MockTransport(unexpected_request),
    ) as http:
        with pytest.raises(ServiceUnavailable):
            await OpenRouterClient(http, None, 100, 1).complete(model="model", messages=[])


async def test_total_provider_deadline_releases_capacity():
    calls = 0

    async def handle(_):
        nonlocal calls
        calls += 1
        if calls == 1:
            await asyncio.sleep(1)
        return httpx.Response(200, json=success())

    async with httpx.AsyncClient(
        base_url="https://example.test/",
        transport=httpx.MockTransport(handle),
    ) as http:
        client = OpenRouterClient(http, SecretStr("secret"), 100, 1, timeout_seconds=0.01)
        with pytest.raises(AIProviderTimeout):
            await client.complete(model="model", messages=[])
        result = await client.complete(model="model", messages=[])
        assert result.text == "Receipt 123"
        assert calls == 2


class RecordingOCR(OCRService):
    def __init__(self):
        self.calls = []

    async def extract(self, image, media_type):
        self.calls.append((image, media_type))
        return OCRResult("Receipt 123", "fake", "vision")


async def test_ocr_valid_image_and_invalid_uploads(client, app, png_image):
    ocr = RecordingOCR()
    app.state.container.ocr = ocr
    response = await client.post(
        "/api/v0/ocr/extractions",
        content=png_image,
        headers={"Content-Type": "image/png"},
    )
    assert response.status_code == 200
    assert response.json()["text"] == "Receipt 123"
    assert ocr.calls == [(png_image, "image/png")]
    for body, media, status in [
        (b"", "image/png", 422),
        (b"corrupt", "image/png", 422),
        (png_image, "image/jpeg", 415),
        (png_image, "application/json", 415),
        (b"x" * 1025, "image/png", 413),
    ]:
        response = await client.post(
            "/api/v0/ocr/extractions",
            content=body,
            headers={"Content-Type": media},
        )
        assert response.status_code == status, response.text
    assert len(ocr.calls) == 1
