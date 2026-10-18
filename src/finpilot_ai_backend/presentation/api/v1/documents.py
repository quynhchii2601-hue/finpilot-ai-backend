"""Tenant-scoped document upload, retrieval, and processing job APIs."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from finpilot_ai_backend.application.documents import (
    DocumentValidationError,
    sniff_file,
    validate_declared_file,
)
from finpilot_ai_backend.application.ports.malware_scanner import MalwareScannerUnavailable
from finpilot_ai_backend.bootstrap import Container
from finpilot_ai_backend.domain.permissions import BusinessRole, Permission
from finpilot_ai_backend.infrastructure.database.document_models import (
    DocumentDuplicateCheckModel,
    DocumentFileModel,
    DocumentModel,
    DocumentProcessingJobModel,
    DocumentUploadSessionModel,
    DocumentVersionModel,
)
from finpilot_ai_backend.infrastructure.database.models import SecurityAuditEventModel, UserModel
from finpilot_ai_backend.presentation.api.dependencies import get_container
from finpilot_ai_backend.presentation.api.v1.auth import current_user, get_session
from finpilot_ai_backend.presentation.api.v1.businesses import (
    BusinessContext,
    business_context,
    require_role,
)

router = APIRouter(tags=["documents"])


class UploadFileRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(gt=0)


class UploadRequest(BaseModel):
    files: list[UploadFileRequest] = Field(min_length=1, max_length=20)


def _can_manage(context: BusinessContext) -> bool:
    return context.membership.role in {
        BusinessRole.OWNER.value,
        BusinessRole.CHIEF_ACCOUNTANT.value,
    }


def _audit(
    session: AsyncSession,
    user_id: UUID,
    business_id: UUID,
    event: str,
    request_id: str,
    metadata: dict[str, object],
) -> None:
    session.add(
        SecurityAuditEventModel(
            id=uuid4(),
            user_id=user_id,
            business_id=business_id,
            event_type=event,
            request_id=request_id,
            metadata_json=json.dumps(metadata, separators=(",", ":")),
            created_at=datetime.now(UTC),
        )
    )


@router.post("/documents/uploads", status_code=201)
async def create_uploads(
    payload: UploadRequest,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    user: Annotated[UserModel, Depends(current_user)],
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    require_role(context, Permission.UPLOAD_DOCUMENTS)
    output: list[dict[str, object]] = []
    now = datetime.now(UTC)
    try:
        for item in payload.files:
            content_type = validate_declared_file(
                item.filename,
                item.content_type,
                item.size_bytes,
                container.settings.document_max_file_bytes,
            )
            upload_id = uuid4()
            object_key = f"quarantine/{context.business.id}/{upload_id.hex}"
            upload = await container.object_storage.create_upload(
                object_key,
                content_type,
                item.size_bytes,
                container.settings.document_upload_ttl_seconds,
            )
            expires_at = now + timedelta(seconds=container.settings.document_upload_ttl_seconds)
            session.add(
                DocumentUploadSessionModel(
                    id=upload_id,
                    business_id=context.business.id,
                    created_by_user_id=user.id,
                    original_filename=item.filename.strip(),
                    declared_content_type=content_type,
                    expected_size_bytes=item.size_bytes,
                    quarantine_object_key=object_key,
                    status="PENDING_UPLOAD",
                    expires_at=expires_at,
                    created_at=now,
                )
            )
            output.append(
                {
                    "upload_id": str(upload_id),
                    "upload_url": upload["url"],
                    "upload_fields": upload["fields"],
                    "expires_at": expires_at.isoformat(),
                }
            )
        _audit(
            session,
            user.id,
            context.business.id,
            "document.upload_initiated",
            request.state.request_id,
            {"count": len(output)},
        )
        await session.commit()
    except DocumentValidationError as exc:
        await session.rollback()
        raise HTTPException(422, str(exc)) from exc
    except (BotoCoreError, ClientError) as exc:
        await session.rollback()
        raise HTTPException(503, "Object storage is temporarily unavailable.") from exc
    return {"uploads": output}


@router.post("/documents/uploads/{upload_id}/complete", status_code=201)
async def complete_upload(
    upload_id: UUID,
    request: Request,
    container: Annotated[Container, Depends(get_container)],
    user: Annotated[UserModel, Depends(current_user)],
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    require_role(context, Permission.UPLOAD_DOCUMENTS)
    upload = await session.scalar(
        select(DocumentUploadSessionModel)
        .where(
            DocumentUploadSessionModel.id == upload_id,
            DocumentUploadSessionModel.business_id == context.business.id,
        )
        .with_for_update()
    )
    if upload is None:
        raise HTTPException(404, "Upload was not found.")
    now = datetime.now(UTC)
    if upload.status == "COMPLETED":
        existing_document = await session.scalar(
            select(DocumentModel).where(
                DocumentModel.upload_session_id == upload.id,
                DocumentModel.business_id == context.business.id,
            )
        )
        if existing_document is not None:
            existing_job = await session.scalar(
                select(DocumentProcessingJobModel).where(
                    DocumentProcessingJobModel.document_id == existing_document.id,
                    DocumentProcessingJobModel.business_id == context.business.id,
                    DocumentProcessingJobModel.idempotency_key
                    == f"ingest:{existing_document.id}:1",
                )
            )
            return {
                "document_id": str(existing_document.id),
                "status": existing_document.status,
                "job_id": str(existing_job.id) if existing_job else None,
                "job_status": existing_job.status if existing_job else None,
            }
    if upload.status not in {"PENDING_UPLOAD", "COMPLETING"}:
        raise HTTPException(409, "Upload is not awaiting completion.")
    lease_until = _as_utc(upload.completion_lease_until) if upload.completion_lease_until else None
    if upload.status == "COMPLETING" and lease_until is not None and lease_until > now:
        raise HTTPException(409, "Upload completion is already in progress.")
    if _as_utc(upload.expires_at) <= now:
        upload.status = "EXPIRED"
        upload.completion_lease_until = None
        await session.commit()
        raise HTTPException(410, "Upload has expired.")
    upload.status = "COMPLETING"
    upload.completion_lease_until = now + timedelta(
        seconds=container.settings.document_upload_completion_lease_seconds
    )
    await session.commit()

    try:
        stored = await container.object_storage.head(upload.quarantine_object_key)
        if (
            stored.size != upload.expected_size_bytes
            or stored.size > container.settings.document_max_file_bytes
        ):
            raise DocumentValidationError(
                "Uploaded file size does not match the upload declaration."
            )
        content = await container.object_storage.read(
            upload.quarantine_object_key,
            stored.version_id,
            container.settings.document_max_file_bytes,
        )
        detected_type = sniff_file(
            upload.original_filename,
            upload.declared_content_type,
            content,
            container.settings.document_max_file_bytes,
        )
    except DocumentValidationError as exc:
        await _set_upload_status(session, upload_id, context.business.id, "REJECTED")
        raise HTTPException(422, str(exc)) from exc
    except (BotoCoreError, ClientError) as exc:
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(409, "Uploaded object is not available yet.") from exc

    try:
        scan_result = await container.malware_scanner.scan(content)
    except MalwareScannerUnavailable as exc:
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(503, "Malware scanning is temporarily unavailable.") from exc
    if not scan_result.clean:
        upload.status = "REJECTED"
        upload.completion_lease_until = None
        _audit(
            session,
            user.id,
            context.business.id,
            "document.malware_rejected",
            request.state.request_id,
            {"upload_id": str(upload.id), "scanner": scan_result.scanner_name},
        )
        await session.commit()
        try:
            await container.object_storage.delete(upload.quarantine_object_key, stored.version_id)
        except (BotoCoreError, ClientError):
            pass
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "malware_detected", "message": "File was rejected."}},
        )

    checksum = hashlib.sha256(content).digest()
    existing = await session.scalar(
        select(DocumentFileModel).where(
            DocumentFileModel.business_id == context.business.id,
            DocumentFileModel.sha256 == checksum,
        )
    )
    if existing is not None:
        await _record_duplicate(
            session,
            upload_id,
            context.business.id,
            existing.document_id,
            checksum,
            request,
            user.id,
        )
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "code": "duplicate_file",
                    "existing_document_id": str(existing.document_id),
                }
            },
        )

    document_id, file_id = uuid4(), uuid4()
    accepted_key = f"accepted/{context.business.id}/{document_id.hex}/{file_id.hex}"
    try:
        object_version_id = await container.object_storage.promote(
            upload.quarantine_object_key, accepted_key, detected_type, stored.version_id
        )
    except (BotoCoreError, ClientError) as exc:
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(503, "Object storage is temporarily unavailable.") from exc

    try:
        accepted_content = await container.object_storage.read(
            accepted_key, object_version_id, container.settings.document_max_file_bytes
        )
    except (BotoCoreError, ClientError, ValueError) as exc:
        try:
            await container.object_storage.delete(accepted_key, object_version_id)
        except (BotoCoreError, ClientError):
            pass
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(503, "Object storage is temporarily unavailable.") from exc
    if hashlib.sha256(accepted_content).digest() != checksum:
        await container.object_storage.delete(accepted_key, object_version_id)
        await _set_upload_status(session, upload_id, context.business.id, "REJECTED")
        raise HTTPException(409, "Uploaded object changed during verification.")

    try:
        current_time = datetime.now(UTC)
        document = DocumentModel(
            id=document_id,
            business_id=context.business.id,
            upload_session_id=upload_id,
            uploaded_by_user_id=user.id,
            status="UPLOADED",
            current_version=1,
            created_at=current_time,
            updated_at=current_time,
        )
        file_record = DocumentFileModel(
            id=file_id,
            business_id=context.business.id,
            document_id=document_id,
            storage_key=accepted_key,
            object_version_id=object_version_id,
            original_filename=upload.original_filename,
            content_type=detected_type,
            byte_size=len(content),
            sha256=checksum,
            malware_scanner_name=scan_result.scanner_name,
            created_at=current_time,
        )
        session.add(document)
        await session.flush()
        session.add(file_record)
        await session.flush()
        session.add(
            DocumentVersionModel(
                id=uuid4(),
                business_id=context.business.id,
                document_id=document_id,
                file_id=file_id,
                version=1,
                created_by_user_id=user.id,
                created_at=current_time,
            )
        )
        job_id = uuid4()
        session.add(
            DocumentProcessingJobModel(
                id=job_id,
                business_id=context.business.id,
                document_id=document_id,
                job_type="DOCUMENT_PREPARATION",
                status="PENDING",
                idempotency_key=f"ingest:{document_id}:1",
                source_version=1,
                attempts=0,
                max_attempts=container.settings.document_job_max_attempts,
                available_at=current_time,
                fencing_token=0,
                result_metadata_json="{}",
                created_by_user_id=user.id,
                created_at=current_time,
                updated_at=current_time,
            )
        )
        session.add(
            DocumentDuplicateCheckModel(
                id=uuid4(),
                business_id=context.business.id,
                upload_session_id=upload_id,
                document_id=document_id,
                check_type="FILE_SHA256",
                fingerprint_hash=checksum,
                created_at=current_time,
            )
        )
        upload.status = "COMPLETED"
        upload.completion_lease_until = None
        upload.completed_at = current_time
        _audit(
            session,
            user.id,
            context.business.id,
            "document.upload_completed",
            request.state.request_id,
            {"document_id": str(document_id), "file_size": len(content), "sha256": checksum.hex()},
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        await container.object_storage.delete(accepted_key, object_version_id)
        existing = await session.scalar(
            select(DocumentFileModel).where(
                DocumentFileModel.business_id == context.business.id,
                DocumentFileModel.sha256 == checksum,
            )
        )
        if existing is not None:
            await _record_duplicate(
                session,
                upload_id,
                context.business.id,
                existing.document_id,
                checksum,
                request,
                user.id,
            )
            return JSONResponse(
                status_code=409,
                content={
                    "error": {
                        "code": "duplicate_file",
                        "existing_document_id": str(existing.document_id),
                    }
                },
            )
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(409, "Document could not be committed; retry completion.") from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        try:
            existing_document = await session.scalar(
                select(DocumentModel).where(
                    DocumentModel.upload_session_id == upload_id,
                    DocumentModel.business_id == context.business.id,
                )
            )
        except SQLAlchemyError:
            raise HTTPException(503, "Document persistence is temporarily unavailable.") from exc
        if existing_document is not None:
            existing_job = await session.scalar(
                select(DocumentProcessingJobModel).where(
                    DocumentProcessingJobModel.document_id == existing_document.id,
                    DocumentProcessingJobModel.business_id == context.business.id,
                    DocumentProcessingJobModel.idempotency_key
                    == f"ingest:{existing_document.id}:1",
                )
            )
            return {
                "document_id": str(existing_document.id),
                "status": existing_document.status,
                "job_id": str(existing_job.id) if existing_job else None,
                "job_status": existing_job.status if existing_job else None,
            }
        try:
            await container.object_storage.delete(accepted_key, object_version_id)
        except (BotoCoreError, ClientError):
            pass
        await _set_upload_status(session, upload_id, context.business.id, "PENDING_UPLOAD")
        raise HTTPException(503, "Document metadata could not be saved; retry completion.") from exc
    return {
        "document_id": str(document_id),
        "status": "UPLOADED",
        "sha256": checksum.hex(),
        "job_id": str(job_id),
        "job_status": "PENDING",
    }


@router.get("/documents")
async def list_documents(
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    status: str | None = None,
    content_type: str | None = None,
    q: str | None = Query(default=None, max_length=128),
) -> dict[str, object]:
    require_role(context, Permission.VIEW_DOCUMENTS)
    query = (
        select(DocumentModel, DocumentFileModel)
        .join(
            DocumentFileModel,
            (DocumentFileModel.document_id == DocumentModel.id)
            & (DocumentFileModel.business_id == DocumentModel.business_id),
        )
        .where(DocumentModel.business_id == context.business.id)
    )
    if status:
        query = query.where(DocumentModel.status == status.upper())
    if content_type:
        query = query.where(DocumentFileModel.content_type == content_type.casefold())
    if q:
        escaped = q.replace("%", "\\%").replace("_", "\\_")
        query = query.where(DocumentFileModel.original_filename.ilike(f"%{escaped}%", escape="\\"))
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (
        await session.execute(
            query.order_by(DocumentModel.created_at.desc(), DocumentModel.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return {
        "items": [_document_response(document, file) for document, file in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/documents/{document_id}")
async def get_document(
    document_id: UUID,
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    require_role(context, Permission.VIEW_DOCUMENTS)
    result = await session.execute(
        select(DocumentModel, DocumentFileModel)
        .join(DocumentFileModel, DocumentFileModel.document_id == DocumentModel.id)
        .where(DocumentModel.id == document_id, DocumentModel.business_id == context.business.id)
    )
    row = result.first()
    if row is None:
        raise HTTPException(404, "Document was not found.")
    return _document_response(*row)


@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: UUID,
    container: Annotated[Container, Depends(get_container)],
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
    inline: bool = False,
) -> dict[str, object]:
    require_role(context, Permission.VIEW_DOCUMENTS)
    result = await session.execute(
        select(DocumentFileModel)
        .join(DocumentModel, DocumentModel.id == DocumentFileModel.document_id)
        .where(DocumentModel.id == document_id, DocumentModel.business_id == context.business.id)
    )
    file = result.scalar_one_or_none()
    if file is None:
        raise HTTPException(404, "Document was not found.")
    if inline and file.content_type not in {"application/pdf", "image/jpeg", "image/png"}:
        raise HTTPException(422, "Inline preview is not supported for this document type.")
    url = await container.object_storage.presign_download(
        file.storage_key,
        file.object_version_id,
        file.original_filename,
        container.settings.document_download_ttl_seconds,
        inline=inline,
    )
    return {"download_url": url, "expires_in": container.settings.document_download_ttl_seconds}


@router.post("/documents/{document_id}/process", status_code=202)
async def enqueue_processing(
    document_id: UUID,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    container: Annotated[Container, Depends(get_container)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> dict[str, object]:
    if not _can_manage(context):
        raise HTTPException(
            403, "Only business owners and chief accountants can process documents."
        )
    document = await session.scalar(
        select(DocumentModel).where(
            DocumentModel.id == document_id,
            DocumentModel.business_id == context.business.id,
        )
    )
    if document is None:
        raise HTTPException(404, "Document was not found.")
    key = f"manual:{document_id}:{idempotency_key}"
    existing = await session.scalar(
        select(DocumentProcessingJobModel).where(
            DocumentProcessingJobModel.business_id == context.business.id,
            DocumentProcessingJobModel.idempotency_key == key,
        )
    )
    if existing is not None:
        return {"job_id": str(existing.id), "status": existing.status}
    job = DocumentProcessingJobModel(
        id=uuid4(),
        business_id=context.business.id,
        document_id=document.id,
        job_type="DOCUMENT_PREPARATION",
        status="PENDING",
        idempotency_key=key,
        source_version=document.current_version,
        attempts=0,
        max_attempts=container.settings.document_job_max_attempts,
        available_at=datetime.now(UTC),
        fencing_token=0,
        result_metadata_json="{}",
        created_by_user_id=user.id,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    session.add(job)
    _audit(
        session,
        user.id,
        context.business.id,
        "document.processing_requested",
        request.state.request_id,
        {"document_id": str(document.id), "job_id": str(job.id)},
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        existing = await session.scalar(
            select(DocumentProcessingJobModel).where(
                DocumentProcessingJobModel.business_id == context.business.id,
                DocumentProcessingJobModel.idempotency_key == key,
            )
        )
        if existing is None:
            raise HTTPException(409, "Idempotency key conflicts with another request.") from exc
        return {"job_id": str(existing.id), "status": existing.status}
    return {"job_id": str(job.id), "status": "PENDING"}


@router.get("/documents/{document_id}/jobs")
async def list_document_jobs(
    document_id: UUID,
    context: Annotated[BusinessContext, Depends(business_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    require_role(context, Permission.VIEW_DOCUMENTS)
    document_exists = await session.scalar(
        select(DocumentModel.id).where(
            DocumentModel.id == document_id,
            DocumentModel.business_id == context.business.id,
        )
    )
    if document_exists is None:
        raise HTTPException(404, "Document was not found.")
    jobs = (
        await session.scalars(
            select(DocumentProcessingJobModel)
            .where(
                DocumentProcessingJobModel.document_id == document_id,
                DocumentProcessingJobModel.business_id == context.business.id,
            )
            .order_by(DocumentProcessingJobModel.created_at.desc())
        )
    ).all()
    return {"items": [_job_response(job) for job in jobs]}


@router.post("/document-jobs/{job_id}/retry", status_code=202)
async def retry_job(
    job_id: UUID,
    request: Request,
    context: Annotated[BusinessContext, Depends(business_context)],
    user: Annotated[UserModel, Depends(current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    if not _can_manage(context):
        raise HTTPException(403, "Only business owners and chief accountants can retry jobs.")
    job = await session.scalar(
        select(DocumentProcessingJobModel)
        .where(
            DocumentProcessingJobModel.id == job_id,
            DocumentProcessingJobModel.business_id == context.business.id,
        )
        .with_for_update()
    )
    if job is None:
        raise HTTPException(404, "Processing job was not found.")
    if job.status not in {"FAILED", "DEAD_LETTER"}:
        raise HTTPException(409, "Only failed or dead-letter jobs can be retried.")
    job.status = "PENDING"
    job.attempts = 0
    job.available_at = datetime.now(UTC)
    job.locked_until = None
    job.last_error_code = None
    job.completed_at = None
    job.fencing_token += 1
    job.manual_retry_count += 1
    job.updated_at = datetime.now(UTC)
    _audit(
        session,
        user.id,
        context.business.id,
        "document.job_retried",
        request.state.request_id,
        {"job_id": str(job.id), "fencing_token": job.fencing_token},
    )
    await session.commit()
    return {"job_id": str(job.id), "status": job.status}


async def _set_upload_status(
    session: AsyncSession, upload_id: UUID, business_id: UUID, status: str
) -> None:
    upload = await session.scalar(
        select(DocumentUploadSessionModel).where(
            DocumentUploadSessionModel.id == upload_id,
            DocumentUploadSessionModel.business_id == business_id,
        )
    )
    if upload is not None and upload.status == "COMPLETING":
        upload.status = status
        upload.completion_lease_until = None
        await session.commit()


async def _record_duplicate(
    session: AsyncSession,
    upload_id: UUID,
    business_id: UUID,
    existing_document_id: UUID,
    checksum: bytes,
    request: Request,
    user_id: UUID,
) -> None:
    upload = await session.scalar(
        select(DocumentUploadSessionModel)
        .where(
            DocumentUploadSessionModel.id == upload_id,
            DocumentUploadSessionModel.business_id == business_id,
        )
        .with_for_update()
    )
    if upload is None:
        raise HTTPException(404, "Upload was not found.")
    upload.status = "DUPLICATE"
    upload.completion_lease_until = None
    session.add(
        DocumentDuplicateCheckModel(
            id=uuid4(),
            business_id=business_id,
            upload_session_id=upload_id,
            matched_document_id=existing_document_id,
            check_type="FILE_SHA256",
            fingerprint_hash=checksum,
            created_at=datetime.now(UTC),
        )
    )
    _audit(
        session,
        user_id,
        business_id,
        "document.duplicate_detected",
        request.state.request_id,
        {"existing_document_id": str(existing_document_id)},
    )
    await session.commit()


def _document_response(document: DocumentModel, file: DocumentFileModel) -> dict[str, object]:
    return {
        "id": str(document.id),
        "business_id": str(document.business_id),
        "status": document.status,
        "version": document.current_version,
        "filename": file.original_filename,
        "content_type": file.content_type,
        "size_bytes": file.byte_size,
        "sha256": file.sha256.hex(),
        "created_at": document.created_at.isoformat(),
    }


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _job_response(job: DocumentProcessingJobModel) -> dict[str, object]:
    return {
        "id": str(job.id),
        "status": job.status,
        "job_type": job.job_type,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "available_at": job.available_at.isoformat(),
        "created_at": job.created_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "last_error_code": job.last_error_code,
        "result": json.loads(job.result_metadata_json),
    }
