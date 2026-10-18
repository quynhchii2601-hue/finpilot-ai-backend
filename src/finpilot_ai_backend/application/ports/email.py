"""Provider-neutral email delivery contract."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class EmailMessage:
    recipient: str
    subject: str
    html: str
    text: str


@dataclass(frozen=True, slots=True)
class EmailReceipt:
    provider_message_id: str


class EmailDeliveryError(Exception):
    """Sanitized provider error; never carries email body or credentials."""

    def __init__(self, code: str, *, retryable: bool, ambiguous: bool = False) -> None:
        super().__init__(code)
        self.code = code[:64]
        self.retryable = retryable
        self.ambiguous = ambiguous


class EmailProvider(Protocol):
    async def send(self, message: EmailMessage, *, idempotency_key: str) -> EmailReceipt: ...
