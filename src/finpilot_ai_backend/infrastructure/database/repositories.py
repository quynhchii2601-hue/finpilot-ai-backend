from datetime import UTC
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.domain.transactions import Transaction, TransactionKind
from finpilot_ai_backend.infrastructure.database.models import TransactionModel


def to_entity(row: TransactionModel) -> Transaction:
    # SQLite (test adapter) drops timezone information; PostgreSQL preserves it.
    return Transaction(
        id=row.id,
        amount=row.amount,
        currency=row.currency,
        kind=TransactionKind(row.kind),
        description=row.description,
        occurred_at=row.occurred_at.replace(tzinfo=UTC)
        if row.occurred_at.tzinfo is None
        else row.occurred_at,
        created_at=row.created_at.replace(tzinfo=UTC)
        if row.created_at.tzinfo is None
        else row.created_at,
    )


class SQLAlchemyTransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, transaction: Transaction) -> None:
        self._session.add(
            TransactionModel(
                id=transaction.id,
                amount=transaction.amount,
                currency=transaction.currency,
                kind=transaction.kind.value,
                description=transaction.description,
                occurred_at=transaction.occurred_at,
                created_at=transaction.created_at,
            )
        )
        await self._session.flush()

    async def get(self, transaction_id: UUID) -> Transaction | None:
        row = await self._session.get(TransactionModel, transaction_id)
        return to_entity(row) if row is not None else None

    async def list(self, *, limit: int, offset: int) -> list[Transaction]:
        query = (
            select(TransactionModel)
            .order_by(
                TransactionModel.created_at.desc(),
                TransactionModel.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return [to_entity(row) for row in (await self._session.scalars(query)).all()]
