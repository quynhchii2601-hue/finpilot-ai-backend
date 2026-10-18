"""Tenant-scoped document storage and durable processing jobs."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from finpilot_ai_backend.infrastructure.database.models import Base


class DocumentUploadSessionModel(Base):
    __tablename__ = "document_upload_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_UPLOAD','COMPLETING','COMPLETED',"
            "'DUPLICATE','REJECTED','EXPIRED')",
            name="ck_document_upload_session_status",
        ),
        CheckConstraint("expected_size_bytes > 0", name="ck_document_upload_size_positive"),
        CheckConstraint(
            "completion_lease_until IS NULL OR status = 'COMPLETING'",
            name="ck_document_upload_completion_lease_state",
        ),
        UniqueConstraint("id", "business_id", name="uq_document_upload_business_id"),
        Index("ix_document_upload_business_created", "business_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    expected_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    quarantine_object_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING_UPLOAD")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completion_lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentModel(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("id", "business_id", name="uq_document_business_id"),
        ForeignKeyConstraint(
            ["upload_session_id", "business_id"],
            ["document_upload_sessions.id", "document_upload_sessions.business_id"],
            ondelete="CASCADE",
            name="fk_document_upload_business",
        ),
        CheckConstraint(
            "status IN ('UPLOADED','PROCESSING','REVIEW_REQUIRED','VERIFIED','FAILED','ARCHIVED')",
            name="ck_document_status",
        ),
        CheckConstraint("current_version >= 1", name="ck_document_current_version_positive"),
        Index("ix_documents_business_created", "business_id", "created_at", "id"),
        Index("ix_documents_business_status", "business_id", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    upload_session_id: Mapped[UUID] = mapped_column(Uuid, unique=True, nullable=False)
    uploaded_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="UPLOADED")
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentFileModel(Base):
    __tablename__ = "document_files"
    __table_args__ = (
        UniqueConstraint("id", "business_id", "document_id", name="uq_document_file_scope"),
        UniqueConstraint("business_id", "sha256", name="uq_document_file_business_sha256"),
        ForeignKeyConstraint(
            ["document_id", "business_id"],
            ["documents.id", "documents.business_id"],
            ondelete="CASCADE",
            name="fk_document_file_document_business",
        ),
        CheckConstraint("byte_size > 0", name="ck_document_file_size_positive"),
        CheckConstraint("length(sha256) = 32", name="ck_document_file_sha256_length"),
        CheckConstraint(
            "length(malware_scanner_name) BETWEEN 1 AND 32", name="ck_document_file_scanner_name"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    document_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    object_version_id: Mapped[str | None] = mapped_column(String(256))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    malware_scanner_name: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentVersionModel(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "business_id"],
            ["documents.id", "documents.business_id"],
            ondelete="CASCADE",
            name="fk_document_version_document_business",
        ),
        ForeignKeyConstraint(
            ["file_id", "business_id", "document_id"],
            ["document_files.id", "document_files.business_id", "document_files.document_id"],
            ondelete="RESTRICT",
            name="fk_document_version_file_scope",
        ),
        CheckConstraint("version >= 1", name="ck_document_version_positive"),
        UniqueConstraint("document_id", "version", name="uq_document_version_number"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    document_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    file_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentDuplicateCheckModel(Base):
    __tablename__ = "document_duplicate_checks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "business_id"],
            ["documents.id", "documents.business_id"],
            ondelete="CASCADE",
            name="fk_duplicate_check_document_business",
        ),
        ForeignKeyConstraint(
            ["matched_document_id", "business_id"],
            ["documents.id", "documents.business_id"],
            ondelete="RESTRICT",
            name="fk_duplicate_match_document_business",
        ),
        ForeignKeyConstraint(
            ["upload_session_id", "business_id"],
            ["document_upload_sessions.id", "document_upload_sessions.business_id"],
            ondelete="CASCADE",
            name="fk_duplicate_upload_business",
        ),
        CheckConstraint(
            "check_type IN ('FILE_SHA256', 'INVOICE_BUSINESS_KEY')",
            name="ck_document_duplicate_check_type",
        ),
        CheckConstraint("length(fingerprint_hash) = 32", name="ck_duplicate_fingerprint_length"),
        UniqueConstraint("upload_session_id", "check_type", name="uq_duplicate_check_session_type"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    upload_session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(Uuid)
    matched_document_id: Mapped[UUID | None] = mapped_column(Uuid)
    check_type: Mapped[str] = mapped_column(String(32), nullable=False)
    fingerprint_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    business_key_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentProcessingJobModel(Base):
    __tablename__ = "document_processing_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "business_id"],
            ["documents.id", "documents.business_id"],
            ondelete="CASCADE",
            name="fk_document_job_document_business",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'DEAD_LETTER')",
            name="ck_document_job_status",
        ),
        CheckConstraint("attempts >= 0 AND max_attempts >= 1", name="ck_document_job_attempts"),
        CheckConstraint("fencing_token >= 0", name="ck_document_job_fencing_token"),
        CheckConstraint("manual_retry_count >= 0", name="ck_document_job_manual_retry_count"),
        UniqueConstraint("business_id", "idempotency_key", name="uq_document_job_idempotency"),
        Index("ix_document_jobs_claim", "status", "available_at", "created_at"),
        Index("ix_document_jobs_document", "business_id", "document_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    business_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    document_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    source_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fencing_token: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manual_retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    result_metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
