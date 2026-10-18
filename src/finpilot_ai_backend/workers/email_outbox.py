"""Executable Resend-backed encrypted email outbox worker."""

import asyncio

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from finpilot_ai_backend.application.email_outbox import EmailOutboxWorker
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.email.resend import ResendEmailProvider


async def run() -> None:
    settings = Settings()
    if settings.resend_api_key is None or settings.email_from is None:
        raise RuntimeError("RESEND_API_KEY and EMAIL_FROM are required to run the email worker.")
    if settings.email_outbox_encryption_key is None:
        raise RuntimeError("EMAIL_OUTBOX_ENCRYPTION_KEY is required to run the email worker.")
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        timeout = httpx.Timeout(20, connect=5)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            provider = ResendEmailProvider(
                client,
                settings.resend_api_key.get_secret_value(),
                settings.email_from,
            )
            worker = EmailOutboxWorker(
                sessions,
                provider,
                encryption_key=settings.email_outbox_encryption_key.get_secret_value(),
                public_app_url=settings.public_app_url,
                max_attempts=settings.email_worker_max_attempts,
                retry_base_seconds=settings.email_worker_retry_base_seconds,
            )
            while True:
                found = await worker.run_once()
                if not found:
                    await asyncio.sleep(settings.email_worker_poll_seconds)
    finally:
        await engine.dispose()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
