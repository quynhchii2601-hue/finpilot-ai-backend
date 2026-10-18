"""PostgreSQL lease, retry, and stale-worker fencing integration tests."""

import asyncio
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.document_jobs import DocumentJobWorker, ProcessingContext
from finpilot_ai_backend.infrastructure.database.document_models import (
    DocumentFileModel,
    DocumentModel,
    DocumentProcessingJobModel,
    DocumentUploadSessionModel,
    DocumentVersionModel,
)
from finpilot_ai_backend.infrastructure.database.models import BusinessModel, UserModel


@pytest.mark.asyncio
async def test_postgres_document_jobs_claim_retry_and_fencing():
    database_url = os.getenv("TEST_POSTGRES_URL")
    storage_endpoint = os.getenv("TEST_S3_ENDPOINT_URL")
    if not database_url or not storage_endpoint:
        if os.getenv("CI"):
            pytest.fail("CI must provide TEST_POSTGRES_URL and TEST_S3_ENDPOINT_URL for P05 tests.")
        pytest.skip("Set TEST_POSTGRES_URL and TEST_S3_ENDPOINT_URL for PostgreSQL/MinIO tests.")
    engine = create_async_engine(database_url, pool_pre_ping=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    now = datetime.now(UTC)
    business_id, user_id, document_id = uuid4(), uuid4(), uuid4()
    upload_id, file_id, version_id = uuid4(), uuid4(), uuid4()
    content = b"%PDF-1.7\nworker fencing fixture"
    checksum = hashlib.sha256(content).digest()
    job_id, retry_job_id = uuid4(), uuid4()
    try:
        async with engine.connect() as connection:
            revision = await connection.scalar(text("SELECT version_num FROM alembic_version"))
            assert revision == "0010_document_management_jobs", (
                "PostgreSQL integration tests require Alembic head 0010_document_management_jobs."
            )
        async with sessions() as session, session.begin():
            session.add(
                BusinessModel(
                    id=business_id,
                    name="P05 worker test",
                    timezone="Asia/Ho_Chi_Minh",
                    currency="VND",
                    created_at=now,
                    updated_at=now,
                )
            )
            session.add(
                UserModel(
                    id=user_id,
                    email=f"p05-{user_id}@example.test",
                    email_normalized=f"p05-{user_id}@example.test",
                    password_hash="test-only-unused",
                    email_verified_at=None,
                    mfa_enabled=False,
                    created_at=now,
                    updated_at=now,
                )
            )
            session.add(
                DocumentUploadSessionModel(
                    id=upload_id,
                    business_id=business_id,
                    created_by_user_id=user_id,
                    original_filename="worker.pdf",
                    declared_content_type="application/pdf",
                    expected_size_bytes=len(content),
                    quarantine_object_key=f"quarantine/{upload_id.hex}",
                    status="COMPLETED",
                    expires_at=now + timedelta(hours=1),
                    completed_at=now,
                    created_at=now,
                )
            )
            session.add(
                DocumentModel(
                    id=document_id,
                    business_id=business_id,
                    upload_session_id=upload_id,
                    uploaded_by_user_id=user_id,
                    status="UPLOADED",
                    current_version=1,
                    created_at=now,
                    updated_at=now,
                )
            )
            session.add(
                DocumentFileModel(
                    id=file_id,
                    business_id=business_id,
                    document_id=document_id,
                    storage_key=f"accepted/{document_id.hex}/{file_id.hex}",
                    object_version_id="test-version-1",
                    original_filename="worker.pdf",
                    content_type="application/pdf",
                    byte_size=len(content),
                    sha256=checksum,
                    malware_scanner_name="clamav-test",
                    created_at=now,
                )
            )
            session.add(
                DocumentVersionModel(
                    id=version_id,
                    business_id=business_id,
                    document_id=document_id,
                    file_id=file_id,
                    version=1,
                    created_by_user_id=user_id,
                    created_at=now,
                )
            )
            session.add_all(
                [
                    _job(job_id, business_id, document_id, "fenced", now),
                ]
            )

        class SlowProcessor:
            def __init__(self):
                self.started = asyncio.Event()
                self.release = asyncio.Event()

            async def process(self, context: ProcessingContext):
                self.started.set()
                await self.release.wait()
                return {"winner": "stale-worker"}

        class FastProcessor:
            async def process(self, context: ProcessingContext):
                return {"winner": "reclaimed-worker"}

        slow = SlowProcessor()
        worker_a = DocumentJobWorker(sessions, slow, max_attempts=3, lease_seconds=10)
        task_a = asyncio.create_task(worker_a.run_once())
        await asyncio.wait_for(slow.started.wait(), timeout=10)
        async with sessions() as session, session.begin():
            await session.execute(
                update(DocumentProcessingJobModel)
                .where(DocumentProcessingJobModel.id == job_id)
                .values(locked_until=datetime.now(UTC) - timedelta(seconds=1))
            )
        worker_b = DocumentJobWorker(sessions, FastProcessor(), max_attempts=3, lease_seconds=10)
        assert await worker_b.run_once()
        slow.release.set()
        assert await task_a
        async with sessions() as session:
            job = await session.get(DocumentProcessingJobModel, job_id)
            assert job.status == "COMPLETED"
            assert job.attempts == 2
            assert job.fencing_token == 2
            assert json.loads(job.result_metadata_json) == {"winner": "reclaimed-worker"}

        async with sessions() as session, session.begin():
            session.add(_job(retry_job_id, business_id, document_id, "retry", datetime.now(UTC)))

        class Fails:
            async def process(self, context: ProcessingContext):
                raise RuntimeError("safe-to-record-only-as-code")

        retry_worker = DocumentJobWorker(
            sessions, Fails(), max_attempts=2, retry_base_seconds=0, lease_seconds=10
        )
        assert await retry_worker.run_once()
        async with sessions() as session:
            retry_job = await session.get(DocumentProcessingJobModel, retry_job_id)
            assert retry_job.status == "PENDING"
            assert retry_job.attempts == 1
            assert retry_job.last_error_code == "runtimeerror"
        assert await retry_worker.run_once()
        async with sessions() as session:
            retry_job = await session.get(DocumentProcessingJobModel, retry_job_id)
            assert retry_job.status == "DEAD_LETTER"
            assert retry_job.attempts == 2
    finally:
        async with sessions() as session, session.begin():
            business = await session.get(BusinessModel, business_id)
            if business is not None:
                await session.delete(business)
        await engine.dispose()


def _job(job_id, business_id, document_id, key, now):
    return DocumentProcessingJobModel(
        id=job_id,
        business_id=business_id,
        document_id=document_id,
        job_type="DOCUMENT_PREPARATION",
        status="PENDING",
        idempotency_key=f"test:{key}:{job_id}",
        source_version=1,
        attempts=0,
        max_attempts=3,
        available_at=now,
        fencing_token=0,
        manual_retry_count=0,
        result_metadata_json="{}",
        created_by_user_id=None,
        created_at=now,
        updated_at=now,
    )
