from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from finpilot_ai_backend.domain.transactions import Transaction


class TransactionRepository(Protocol):
    async def add(self, transaction: Transaction) -> None: ...
    async def get(self, transaction_id: UUID) -> Transaction | None: ...
    async def list(self, *, limit: int, offset: int) -> list[Transaction]: ...


class UnitOfWork(Protocol):
    transactions: TransactionRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    async def commit(self) -> None: ...
