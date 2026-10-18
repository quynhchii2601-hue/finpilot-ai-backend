import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from finpilot_ai_backend.application.transactions import TransactionUseCases
from finpilot_ai_backend.bootstrap import Container
from finpilot_ai_backend.infrastructure.database.unit_of_work import SQLAlchemyUnitOfWork

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDependency = Annotated[Container, Depends(get_container)]


def require_api_key(
    container: ContainerDependency,
    api_key: Annotated[str | None, Depends(api_key_header)],
) -> None:
    configured_key = container.settings.demo_api_key
    if configured_key is None:
        raise HTTPException(503, "DEMO_API_KEY is not configured.")
    if api_key is None or not secrets.compare_digest(
        api_key.encode(),
        configured_key.get_secret_value().encode(),
    ):
        raise HTTPException(401, "Invalid or missing API key.")


def get_transaction_use_cases(container: ContainerDependency) -> TransactionUseCases:
    return TransactionUseCases(SQLAlchemyUnitOfWork(container.sessions))
