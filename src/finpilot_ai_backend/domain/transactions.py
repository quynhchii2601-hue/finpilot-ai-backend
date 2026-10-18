import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from finpilot_ai_backend.domain.errors import DomainError


class TransactionKind(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True, slots=True)
class Transaction:
    id: UUID
    amount: Decimal
    currency: str
    kind: TransactionKind
    description: str
    occurred_at: datetime
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.amount.is_finite() or not 0 < self.amount < Decimal("1e16"):
            raise DomainError("Amount must be positive and less than 10^16.")
        if self.amount != self.amount.quantize(Decimal("0.0001")):
            raise DomainError("Amount supports at most four decimal places.")
        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise DomainError("Currency must be a three-letter uppercase code.")
        if not isinstance(self.kind, TransactionKind):
            raise DomainError("Invalid transaction kind.")
        if not self.description.strip() or len(self.description) > 500:
            raise DomainError("Description must contain 1 to 500 characters.")
        if any(value.utcoffset() is None for value in (self.occurred_at, self.created_at)):
            raise DomainError("Timestamps must include a timezone.")
