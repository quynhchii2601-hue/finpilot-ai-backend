"""Executable PostgreSQL-backed document preparation worker."""

import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.document_jobs import (
    DocumentJobWorker,
    StorageIntegrityProcessor,
)
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.storage.s3 import S3ObjectStorage


async def run() -> None:
    settings = Settings()
    if not settings.s3_bucket:
        raise RuntimeError("S3_BUCKET is required to run the document worker.")
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        processor = StorageIntegrityProcessor(
            S3ObjectStorage(settings), settings.document_max_file_bytes
        )
        worker = DocumentJobWorker(
            sessions,
            processor,
            max_attempts=settings.document_job_max_attempts,
            retry_base_seconds=settings.document_job_retry_base_seconds,
            timeout_seconds=settings.document_job_timeout_seconds,
            lease_seconds=settings.document_job_lease_seconds,
        )
        while True:
            found = await worker.run_once()
            if not found:
                await asyncio.sleep(settings.document_job_poll_seconds)
    finally:
        await engine.dispose()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
