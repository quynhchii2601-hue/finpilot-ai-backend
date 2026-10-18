from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from finpilot_ai_backend.application.ports.llm import LLMService
from finpilot_ai_backend.application.ports.malware_scanner import (
    MalwareScanner,
    MalwareScannerUnavailable,
    MalwareScanResult,
)
from finpilot_ai_backend.application.ports.object_storage import ObjectStorage
from finpilot_ai_backend.application.ports.ocr import OCRService
from finpilot_ai_backend.infrastructure.ai.llm.factory import create_llm_service
from finpilot_ai_backend.infrastructure.ai.ocr.factory import create_ocr_service
from finpilot_ai_backend.infrastructure.ai.shared.openrouter_client import OpenRouterClient
from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.malware.clamav import ClamAVScanner
from finpilot_ai_backend.infrastructure.storage.s3 import S3ObjectStorage


@dataclass(slots=True)
class Container:
    settings: Settings
    engine: AsyncEngine
    sessions: async_sessionmaker[AsyncSession]
    llm: LLMService
    ocr: OCRService
    object_storage: ObjectStorage
    malware_scanner: MalwareScanner


class UnavailableMalwareScanner:
    async def scan(self, content: bytes) -> MalwareScanResult:
        raise MalwareScannerUnavailable("Malware scanner is not configured.")


def build_lifespan(settings: Settings):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        try:
            async with httpx.AsyncClient(
                base_url=settings.openrouter_base_url.rstrip("/") + "/",
                timeout=httpx.Timeout(settings.ai_timeout_seconds),
                limits=httpx.Limits(max_connections=settings.ai_max_concurrent_requests),
                follow_redirects=False,
            ) as http:
                client = OpenRouterClient(
                    http,
                    settings.openrouter_api_key,
                    settings.ai_max_output_tokens,
                    settings.ai_max_concurrent_requests,
                    settings.ai_timeout_seconds,
                )
                app.state.container = Container(
                    settings=settings,
                    engine=engine,
                    sessions=async_sessionmaker(engine, expire_on_commit=False),
                    llm=create_llm_service(settings, client),
                    ocr=create_ocr_service(settings, client),
                    object_storage=S3ObjectStorage(settings),
                    malware_scanner=(
                        ClamAVScanner(
                            settings.malware_scanner_host,
                            settings.malware_scanner_port,
                            settings.malware_scanner_timeout_seconds,
                        )
                        if settings.malware_scanner_host
                        else UnavailableMalwareScanner()
                    ),
                )
                yield
        finally:
            await engine.dispose()

    return lifespan
