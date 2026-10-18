from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from finpilot_ai_backend.domain.transactions import TransactionKind


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    amount: Decimal = Field(gt=0, lt=Decimal("1e16"), max_digits=20, decimal_places=4)
    currency: str = Field(pattern=r"^[A-Z]{3}$", examples=["VND"])
    kind: TransactionKind
    description: str = Field(min_length=1, max_length=500)
    occurred_at: AwareDatetime

    @field_validator("amount", mode="before")
    @classmethod
    def reject_float_amount(cls, value: object) -> object:
        if isinstance(value, (float, bool)):
            raise ValueError("Send amount as a decimal string or integer, never a JSON float")
        return value


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    amount: Decimal
    currency: str
    kind: TransactionKind
    description: str
    occurred_at: datetime
    created_at: datetime


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    limit: int
    offset: int


class CompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    prompt: str = Field(min_length=1, max_length=16000)


class AIResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    text: str
    provider: str
    model: str | None
    input_tokens: int | None
    output_tokens: int | None


class OCRResponse(AIResponse):
    """OCR providers may omit model identifiers and token usage."""


class LLMResponse(AIResponse):
    model: str
