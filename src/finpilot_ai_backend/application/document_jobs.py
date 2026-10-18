"""Durable, fenced background processing for uploaded documents."""

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finpilot_ai_backend.application.ports.object_storage import ObjectStorage
from finpilot_ai_backend.infrastructure.database.document_models import (
    DocumentFileModel,
    DocumentProcessingJobModel,
    DocumentVersionModel,
)


@dataclass(frozen=True, slots=True)
class ProcessingContext:
    job_id: UUID
    business_id: UUID
    document_id: UUID
    source_version: int
    fencing_token: int
    storage_key: str
    object_version_id: str | None
    sha256: bytes
    byte_size: int


class DocumentProcessor(Protocol):
    async def process(self, context: ProcessingContext) -> dict[str, object]: ...


class StorageIntegrityProcessor:
    """P05 preparation only: verify the immutable stored source for P06."""

    def __init__(self, storage: ObjectStorage, max_bytes: int) -> None:
        self._storage = storage
        self._max_bytes = max_bytes

    async def process(self, context: ProcessingContext) -> dict[str, object]:
        content = await self._storage.read(
            context.storage_key, context.object_version_id, self._max_bytes
        )
        if len(content) != context.byte_size or hashlib.sha256(content).digest() != context.sha256:
            raise RuntimeError("stored_source_integrity_failed")
        return {"outcome": "ready_for_p06", "source_checksum_verified": True}


@dataclass(frozen=True, slots=True)
class _Claim:
    context: ProcessingContext
    attempts: int
    max_attempts: int


class DocumentJobWorker:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        processor: DocumentProcessor,
        *,
        max_attempts: int = 5,
        retry_base_seconds: int = 10,
        timeout_seconds: int = 120,
        lease_seconds: int = 180,
    ) -> None:
        self._sessions = sessions
        self._processor = processor
        self._max_attempts = max_attempts
        self._retry_base_seconds = retry_base_seconds
        self._timeout_seconds = timeout_seconds
        self._lease_seconds = lease_seconds

    async def run_once(self) -> bool:
        claim = await self._claim()
        if claim is None:
            return False
        try:
            result = await asyncio.wait_for(
                self._processor.process(claim.context), timeout=self._timeout_seconds
            )
            serialized = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            if len(serialized) > 8192:
                raise RuntimeError("processor_result_too_large")
        except Exception as exc:
            await self._record_failure(claim, _safe_error_code(type(exc).__name__))
            return True
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(DocumentProcessingJobModel)
                .where(
                    DocumentProcessingJobModel.id == claim.context.job_id,
                    DocumentProcessingJobModel.status == "PROCESSING",
                    DocumentProcessingJobModel.fencing_token == claim.context.fencing_token,
                )
                .with_for_update()
            )
            if job is not None:
                job.status = "COMPLETED"
                job.locked_until = None
                job.completed_at = datetime.now(UTC)
                job.last_error_code = None
                job.result_metadata_json = serialized
                job.updated_at = datetime.now(UTC)
        return True

    async def _claim(self) -> _Claim | None:
        now = datetime.now(UTC)
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(DocumentProcessingJobModel)
                .where(
                    or_(
                        (
                            (DocumentProcessingJobModel.status == "PENDING")
                            & (DocumentProcessingJobModel.available_at <= now)
                        ),
                        (
                            (DocumentProcessingJobModel.status == "PROCESSING")
                            & (DocumentProcessingJobModel.locked_until < now)
                        ),
                    )
                )
                .order_by(
                    DocumentProcessingJobModel.available_at, DocumentProcessingJobModel.created_at
                )
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if job is None:
                return None
            if job.attempts >= min(job.max_attempts, self._max_attempts):
                job.status = "DEAD_LETTER"
                job.locked_until = None
                job.last_error_code = "max_attempts_exhausted"
                job.updated_at = now
                return None
            version = await session.scalar(
                select(DocumentVersionModel).where(
                    DocumentVersionModel.document_id == job.document_id,
                    DocumentVersionModel.business_id == job.business_id,
                    DocumentVersionModel.version == job.source_version,
                )
            )
            file = (
                await session.get(DocumentFileModel, version.file_id)
                if version is not None
                else None
            )
            if file is None:
                job.status = "FAILED"
                job.last_error_code = "source_unavailable"
                job.updated_at = now
                return None
            job.status = "PROCESSING"
            job.attempts += 1
            job.fencing_token += 1
            job.locked_until = now + timedelta(seconds=self._lease_seconds)
            job.started_at = job.started_at or now
            job.updated_at = now
            context = ProcessingContext(
                job.id,
                job.business_id,
                job.document_id,
                job.source_version,
                job.fencing_token,
                file.storage_key,
                file.object_version_id,
                file.sha256,
                file.byte_size,
            )
            return _Claim(context, job.attempts, job.max_attempts)

    async def _record_failure(self, claim: _Claim, error_code: str) -> None:
        now = datetime.now(UTC)
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(DocumentProcessingJobModel)
                .where(
                    DocumentProcessingJobModel.id == claim.context.job_id,
                    DocumentProcessingJobModel.status == "PROCESSING",
                    DocumentProcessingJobModel.fencing_token == claim.context.fencing_token,
                )
                .with_for_update()
            )
            if job is None:
                return
            job.locked_until = None
            job.last_error_code = error_code
            job.updated_at = now
            if job.attempts >= min(job.max_attempts, self._max_attempts):
                job.status = "DEAD_LETTER"
            else:
                job.status = "PENDING"
                delay = min(self._retry_base_seconds * (2 ** (job.attempts - 1)), 6 * 60 * 60)
                job.available_at = now + timedelta(seconds=delay)


def _safe_error_code(value: str) -> str:
    normalized = "".join(ch.casefold() if ch.isalnum() else "_" for ch in value)
    return normalized.strip("_")[:64] or "processing_failed"
