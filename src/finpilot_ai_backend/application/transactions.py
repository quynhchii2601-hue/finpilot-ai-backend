from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from finpilot_ai_backend.application.ports.persistence import UnitOfWork
from finpilot_ai_backend.domain.errors import TransactionNotFound
from finpilot_ai_backend.domain.transactions import Transaction, TransactionKind


class TransactionUseCases:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def create(
        self,
        *,
        amount: Decimal,
        currency: str,
        kind: TransactionKind,
        description: str,
        occurred_at: datetime,
    ) -> Transaction:
        transaction = Transaction(
            id=uuid4(),
            amount=amount,
            currency=currency,
            kind=kind,
            description=description.strip(),
            occurred_at=occurred_at,
            created_at=datetime.now(UTC),
        )
        async with self._uow as uow:
            await uow.transactions.add(transaction)
            await uow.commit()
        return transaction

    async def get(self, transaction_id: UUID) -> Transaction:
        async with self._uow as uow:
            transaction = await uow.transactions.get(transaction_id)
        if transaction is None:
            raise TransactionNotFound("Transaction not found.")
        return transaction

    async def list(self, *, limit: int, offset: int) -> list[Transaction]:
        async with self._uow as uow:
            return await uow.transactions.list(limit=limit, offset=offset)
