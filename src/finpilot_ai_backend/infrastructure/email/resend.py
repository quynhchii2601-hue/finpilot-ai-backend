"""Resend HTTP adapter. Provider response bodies are never logged or surfaced."""

import httpx

from finpilot_ai_backend.application.ports.email import (
    EmailDeliveryError,
    EmailMessage,
    EmailReceipt,
)


class ResendEmailProvider:
    def __init__(self, client: httpx.AsyncClient, api_key: str, sender: str) -> None:
        self._client = client
        self._api_key = api_key
        self._sender = sender

    async def send(self, message: EmailMessage, *, idempotency_key: str) -> EmailReceipt:
        try:
            response = await self._client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Idempotency-Key": idempotency_key,
                },
                json={
                    "from": self._sender,
                    "to": [message.recipient],
                    "subject": message.subject,
                    "html": message.html,
                    "text": message.text,
                },
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise EmailDeliveryError("delivery_unknown", retryable=True, ambiguous=True) from exc
        if response.status_code >= 400:
            code = _provider_error_code(response)
            retryable = response.status_code in {408, 409, 429} or response.status_code >= 500
            raise EmailDeliveryError(
                code,
                retryable=retryable,
                ambiguous=code == "concurrent_idempotent_requests",
            )
        try:
            message_id = response.json()["id"]
        except (ValueError, KeyError, TypeError) as exc:
            raise EmailDeliveryError("delivery_unknown", retryable=True, ambiguous=True) from exc
        if not isinstance(message_id, str) or not message_id:
            raise EmailDeliveryError("delivery_unknown", retryable=True, ambiguous=True)
        return EmailReceipt(message_id)


def _provider_error_code(response: httpx.Response) -> str:
    try:
        value = response.json().get("name") or response.json().get("code") or "provider_error"
    except (ValueError, AttributeError):
        return f"http_{response.status_code}"
    if not isinstance(value, str):
        return f"http_{response.status_code}"
    sanitized = "".join(
        character for character in value.casefold() if character.isalnum() or character in "_-"
    )
    return sanitized[:64] or f"http_{response.status_code}"
