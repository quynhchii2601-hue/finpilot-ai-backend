from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from finpilot_ai_backend.application.transactions import TransactionUseCases
from finpilot_ai_backend.presentation.api.dependencies import get_transaction_use_cases
from finpilot_ai_backend.presentation.api.v0.schemas import (
    TransactionCreate,
    TransactionPage,
    TransactionResponse,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])
UseCases = Annotated[TransactionUseCases, Depends(get_transaction_use_cases)]


@router.post("", response_model=TransactionResponse, status_code=201)
async def create_transaction(payload: TransactionCreate, use_cases: UseCases):
    return await use_cases.create(**payload.model_dump())


@router.get("", response_model=TransactionPage)
async def list_transactions(
    use_cases: UseCases,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
):
    items = await use_cases.list(limit=limit, offset=offset)
    return {"items": items, "limit": limit, "offset": offset}


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(transaction_id: UUID, use_cases: UseCases):
    return await use_cases.get(transaction_id)
