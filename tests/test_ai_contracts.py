import json
from dataclasses import FrozenInstanceError

import httpx
import pytest
from pydantic import SecretStr

from finpilot_ai_backend.application.ports.ai import AIResult
from finpilot_ai_backend.application.ports.llm import LLMResult, LLMService
from finpilot_ai_backend.application.ports.ocr import OCRResult, OCRService
from finpilot_ai_backend.infrastructure.ai.llm.factory import create_llm_service
from finpilot_ai_backend.infrastructure.ai.ocr.factory import create_ocr_service
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient
from finpilot_ai_backend.infrastructure.config import Settings


@pytest.mark.parametrize("service", [OCRService, LLMService])
def test_provider_contract_requires_implementation(service):
    with pytest.raises(TypeError, match="abstract"):
        service()


@pytest.mark.parametrize("result_type", [AIResult, OCRResult, LLMResult])
def test_normalized_results_are_immutable_and_preserve_metadata(result_type):
    result = result_type(
        text="Invoice: 1.000 VND",
        provider="example",
        model="example/model",
        input_tokens=0,
        output_tokens=32,
    )
    assert result.text == "Invoice: 1.000 VND"
    assert result.provider == "example"
    assert result.model == "example/model"
    assert result.input_tokens == 0 and result.output_tokens == 32
    with pytest.raises(FrozenInstanceError):
        result.text = "changed"


@pytest.mark.parametrize("result_type", [AIResult, OCRResult, LLMResult])
@pytest.mark.parametrize(
    "invalid",
    [
        {"text": None},
        {"provider": " "},
        {"provider": 123},
        {"model": ""},
        {"model": 123},
        {"input_tokens": -1},
        {"output_tokens": -1},
        {"input_tokens": True},
        {"output_tokens": 1.5},
    ],
)
def test_normalized_results_validate_metadata(result_type, invalid):
    values = {"text": "Receipt", "provider": "example", "model": "example/model", **invalid}
    with pytest.raises(ValueError):
        result_type(**values)


def test_llm_requires_model_while_ocr_metadata_is_optional():
    with pytest.raises(TypeError):
        LLMResult(text="Answer", provider="example")
    with pytest.raises(ValueError, match="model"):
        LLMResult(text="Answer", provider="example", model=None)
    result = OCRResult(text="Receipt", provider="dedicated-ocr")
    assert result.model is result.input_tokens is result.output_tokens is None


class DedicatedOCR(OCRService):
    async def extract(self, image: bytes, media_type: str) -> OCRResult:
        return OCRResult(text="Invoice 123", provider="dedicated-ocr")


async def test_non_llm_ocr_serializes_optional_metadata(client, app, png_image):
    app.state.container.ocr = DedicatedOCR()
    response = await client.post(
        "/api/v0/ocr/extractions",
        content=png_image,
        headers={"Content-Type": "image/png"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "text": "Invoice 123",
        "provider": "dedicated-ocr",
        "model": None,
        "input_tokens": None,
        "output_tokens": None,
    }


def test_openapi_distinguishes_ocr_and_llm_metadata(app):
    schema = app.openapi()
    components = schema["components"]["schemas"]
    llm_model = components["LLMResponse"]["properties"]["model"]
    ocr_model = components["OCRResponse"]["properties"]["model"]
    assert llm_model["type"] == "string"
    assert {option["type"] for option in ocr_model["anyOf"]} == {"string", "null"}
    for path, expected in [
        ("/api/v0/llm/completions", "LLMResponse"),
        ("/api/v0/ocr/extractions", "OCRResponse"),
    ]:
        response = schema["paths"][path]["post"]["responses"]["200"]
        assert response["content"]["application/json"]["schema"]["$ref"].endswith(expected)


@pytest.mark.parametrize("capability", ["ocr", "llm"])
@pytest.mark.parametrize("wrong_type", ["raw", "other_capability", "base"])
async def test_wrong_provider_result_is_rejected_without_exposing_content(
    client,
    app,
    png_image,
    capability,
    wrong_type,
):
    secret = "private-provider-receipt-and-api-key"
    if wrong_type == "raw":
        invalid = {"raw_response": secret}
    elif wrong_type == "base":
        invalid = AIResult(secret, "example", "model")
    else:
        result_type = LLMResult if capability == "ocr" else OCRResult
        invalid = result_type(secret, "example", "model")

    class InvalidOCR(OCRService):
        async def extract(self, image, media_type):
            return invalid

    class InvalidLLM(LLMService):
        async def complete(self, prompt):
            return invalid

    if capability == "ocr":
        app.state.container.ocr = InvalidOCR()
        response = await client.post(
            "/api/v0/ocr/extractions",
            content=png_image,
            headers={"Content-Type": "image/png"},
        )
    else:
        app.state.container.llm = InvalidLLM()
        response = await client.post("/api/v0/llm/completions", json={"prompt": "Summarize"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "ai_provider_error"
    assert secret not in response.text


async def test_independent_capability_factories_honor_model_configuration(png_image):
    requests = []

    def handle(request):
        payload = json.loads(request.content)
        requests.append(payload)
        return httpx.Response(
            200,
            json={
                "model": payload["model"],
                "choices": [{"finish_reason": "stop", "message": {"content": "Result"}}],
            },
        )

    settings = Settings(
        _env_file=None,
        llm_provider="openrouter",
        ocr_provider="openrouter",
        llm_model="vendor/chat",
        ocr_model="vendor/vision",
    )
    async with httpx.AsyncClient(
        base_url="https://example.test/",
        transport=httpx.MockTransport(handle),
    ) as http:
        transport = OpenRouterClient(http, SecretStr("fake-key"), 100, 1)
        llm = create_llm_service(settings, transport)
        ocr = create_ocr_service(settings, transport)
        assert isinstance(llm, LLMService)
        assert isinstance(ocr, OCRService)
        completion = await llm.complete("Budget")
        extraction = await ocr.extract(png_image, "image/png")
    assert type(completion) is LLMResult and completion.model == "vendor/chat"
    assert type(extraction) is OCRResult and extraction.model == "vendor/vision"
    assert [payload["model"] for payload in requests] == ["vendor/chat", "vendor/vision"]
    assert completion.input_tokens is extraction.output_tokens is None
