import asyncio
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import SecretStr

from finpilot_ai_backend.application.errors import (
    AIProviderError,
    AIProviderTimeout,
    ServiceUnavailable,
)


@dataclass(frozen=True, slots=True)
class OpenRouterCompletion:
    """Internal transport output. Capability adapters map this to application results."""

    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None


class OpenRouterClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        api_key: SecretStr | None,
        max_output_tokens: int,
        max_concurrent_requests: int,
        timeout_seconds: float = 60,
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._max_output_tokens = max_output_tokens
        self._semaphore = asyncio.Semaphore(max_concurrent_requests)
        self._timeout_seconds = timeout_seconds

    async def complete(self, *, model: str, messages: list[dict[str, Any]]) -> OpenRouterCompletion:
        if self._api_key is None:
            raise ServiceUnavailable("AI provider is not configured.")
        try:
            # A short queue deadline prevents unbounded request buildup during a demo.
            await asyncio.wait_for(self._semaphore.acquire(), timeout=1)
        except TimeoutError:
            raise ServiceUnavailable("AI capacity reached. Try again shortly.") from None
        try:
            try:
                async with asyncio.timeout(self._timeout_seconds):
                    response = await self._http.post(
                        "chat/completions",
                        headers={"Authorization": f"Bearer {self._api_key.get_secret_value()}"},
                        json={
                            "model": model,
                            "messages": messages,
                            "max_tokens": self._max_output_tokens,
                            "stream": False,
                        },
                    )
                response.raise_for_status()
            except (httpx.TimeoutException, TimeoutError):
                raise AIProviderTimeout("AI provider timed out.") from None
            except httpx.HTTPError:
                # Do not include upstream bodies, prompts, image contents or credentials.
                raise AIProviderError("AI provider request failed.") from None
            try:
                payload = response.json()
                choice = payload["choices"][0]
                if choice.get("finish_reason") != "stop":
                    raise ValueError("Incomplete or refused response")
                content = choice["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("Missing text")
                usage = payload.get("usage") or {}
                actual_model = payload.get("model", model)
                if not isinstance(actual_model, str) or not actual_model.strip():
                    raise ValueError("Invalid model")
                return OpenRouterCompletion(
                    text=content,
                    model=actual_model,
                    input_tokens=self._token_count(usage.get("prompt_tokens")),
                    output_tokens=self._token_count(usage.get("completion_tokens")),
                )
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                raise AIProviderError(
                    "AI provider returned an invalid or incomplete response."
                ) from None
        finally:
            self._semaphore.release()

    @staticmethod
    def _token_count(value: object) -> int | None:
        return value if type(value) is int and value >= 0 else None
