from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import select

from finpilot_ai_backend.application.document_jobs import (
    DocumentJobWorker,
    StorageIntegrityProcessor,
)
from finpilot_ai_backend.application.documents import (
    DocumentValidationError,
    invoice_business_fingerprint,
    sniff_file,
)
from finpilot_ai_backend.application.ports.malware_scanner import MalwareScanResult
from finpilot_ai_backend.application.ports.object_storage import StoredObject
from finpilot_ai_backend.domain.permissions import BusinessRole
from finpilot_ai_backend.infrastructure.database.document_models import (
    DocumentDuplicateCheckModel,
    DocumentFileModel,
    DocumentModel,
    DocumentProcessingJobModel,
    DocumentUploadSessionModel,
)
from finpilot_ai_backend.infrastructure.database.models import UserBusinessAccessModel, UserModel


class MemoryObjectStorage:
    def __init__(self):
        self.objects: dict[str, tuple[bytes, str, str]] = {}

    async def create_upload(self, key, content_type, exact_size, expires):
        return {"url": "http://storage.test/upload", "fields": {"key": key}}

    async def head(self, key):
        content, content_type, version = self.objects[key]
        return StoredObject(len(content), content_type, version)

    async def read(self, key, version_id, max_bytes):
        content = self.objects[key][0]
        if len(content) > max_bytes:
            raise ValueError("too large")
        return content

    async def promote(self, source_key, destination_key, content_type, source_version_id=None):
        self.objects[destination_key] = (self.objects[source_key][0], content_type, "accepted-v1")
        return "accepted-v1"

    async def presign_download(self, key, version_id, filename, expires, *, inline=False):
        mode = "inline" if inline else "attachment"
        return f"http://storage.test/download/{key}?expires={expires}&mode={mode}"

    async def delete(self, key, version_id=None):
        self.objects.pop(key, None)


class CleanMalwareScanner:
    async def scan(self, content: bytes) -> MalwareScanResult:
        return MalwareScanResult(clean=True, scanner_name="clamav-test")


class InfectedMalwareScanner:
    async def scan(self, content: bytes) -> MalwareScanResult:
        return MalwareScanResult(clean=False, scanner_name="clamav-test")


class UnavailableTestScanner:
    async def scan(self, content: bytes) -> MalwareScanResult:
        from finpilot_ai_backend.application.ports.malware_scanner import (
            MalwareScannerUnavailable,
        )

        raise MalwareScannerUnavailable("test scanner unavailable")


@pytest.mark.parametrize(
    ("filename", "content_type", "content"),
    [
        ("invoice.pdf", "application/pdf", b"%PDF-1.7\nfixture"),
        ("invoice.xml", "application/xml", b"<Invoice><ID>1</ID></Invoice>"),
    ],
)
def test_document_file_signatures(filename, content_type, content):
    assert sniff_file(filename, content_type, content, 1024) == content_type


def test_document_rejects_path_mime_spoof_and_xml_external_entities():
    for filename, content_type, content in [
        ("../invoice.pdf", "application/pdf", b"%PDF-1.7"),
        ("invoice.pdf", "application/pdf", b"not a pdf"),
        (
            "invoice.xml",
            "application/xml",
            b'<!DOCTYPE foo [<!ENTITY x SYSTEM "file:///etc/passwd">]><foo>&x;</foo>',
        ),
    ]:
        with pytest.raises(DocumentValidationError):
            sniff_file(filename, content_type, content, 1024)


def test_invoice_business_duplicate_fingerprint_is_stable_and_versioned():
    from datetime import date

    first = invoice_business_fingerprint(
        "  VN 001 ", " INV-01 ", date(2026, 1, 2), Decimal("100.00"), b"test-key"
    )
    same = invoice_business_fingerprint(
        "vn001", "inv-01", date(2026, 1, 2), Decimal("100"), b"test-key"
    )
    different = invoice_business_fingerprint(
        "vn001", "inv-02", date(2026, 1, 2), Decimal("100"), b"test-key"
    )
    assert len(first) == 32
    assert first == same
    assert first != different
    with pytest.raises(DocumentValidationError):
        invoice_business_fingerprint("vn001", "inv-01", date(2026, 1, 2), 100.0, b"test-key")


@pytest.mark.asyncio
async def test_upload_duplicates_tenant_isolation_roles_and_job_worker(client, app):
    storage = MemoryObjectStorage()
    app.state.container.object_storage = storage
    app.state.container.malware_scanner = CleanMalwareScanner()
    auth = await _verified_login(client, app, "documents-owner@example.com")
    authorization = {"Authorization": f"Bearer {auth['access_token']}"}
    created = await client.post(
        "/api/v1/businesses",
        headers=authorization,
        json={"name": "Documents Co", "timezone": "Asia/Ho_Chi_Minh", "currency": "VND"},
    )
    assert created.status_code == 201, created.text
    business_id = UUID(created.json()["business_id"])
    headers = {**authorization, "X-Business-ID": str(business_id)}

    invalid = await client.post(
        "/api/v1/documents/uploads",
        headers=headers,
        json={
            "files": [
                {
                    "filename": "../../private.pdf",
                    "content_type": "application/pdf",
                    "size_bytes": 10,
                }
            ]
        },
    )
    assert invalid.status_code == 422
    upload_response = await _begin_upload(client, headers, "invoice.pdf", b"%PDF-1.7\nvalid-file")
    upload_id = UUID(upload_response)
    await _put_quarantine_object(app, storage, upload_id, b"%PDF-1.7\nvalid-file")
    complete = await client.post(f"/api/v1/documents/uploads/{upload_id}/complete", headers=headers)
    assert complete.status_code == 201, complete.text
    document_id = UUID(complete.json()["document_id"])
    assert complete.json()["job_status"] == "PENDING"

    listed = await client.get("/api/v1/documents?page=1&page_size=10&q=invoice", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == str(document_id)
    assert (
        await client.get(f"/api/v1/documents/{document_id}", headers=headers)
    ).status_code == 200
    download = await client.get(f"/api/v1/documents/{document_id}/download", headers=headers)
    assert download.status_code == 200
    assert "download_url" in download.json()

    duplicate_id = UUID(
        await _begin_upload(client, headers, "same-invoice.pdf", b"%PDF-1.7\nvalid-file")
    )
    await _put_quarantine_object(app, storage, duplicate_id, b"%PDF-1.7\nvalid-file")
    duplicate = await client.post(
        f"/api/v1/documents/uploads/{duplicate_id}/complete", headers=headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "duplicate_file"

    second_business = await client.post(
        "/api/v1/businesses",
        headers=authorization,
        json={"name": "Other Co", "timezone": "Asia/Ho_Chi_Minh", "currency": "VND"},
    )
    other_headers = {
        **authorization,
        "X-Business-ID": second_business.json()["business_id"],
    }
    assert (
        await client.get(f"/api/v1/documents/{document_id}", headers=other_headers)
    ).status_code == 404

    # The same user may hold a different role in this business; staff can view/upload only.
    async with app.state.container.sessions() as session:
        user = await session.scalar(
            select(UserModel).where(UserModel.email_normalized == "documents-owner@example.com")
        )
        membership = await session.scalar(
            select(UserBusinessAccessModel).where(
                UserBusinessAccessModel.user_id == user.id,
                UserBusinessAccessModel.business_id == business_id,
            )
        )
        membership.role = BusinessRole.ACCOUNTING_STAFF.value
        await session.commit()
    forbidden = await client.post(
        f"/api/v1/documents/{document_id}/process",
        headers={**headers, "Idempotency-Key": "manual-process-001"},
    )
    assert forbidden.status_code == 403

    async with app.state.container.sessions() as session:
        membership = await session.scalar(
            select(UserBusinessAccessModel).where(
                UserBusinessAccessModel.business_id == business_id
            )
        )
        membership.role = BusinessRole.CHIEF_ACCOUNTANT.value
        await session.commit()
    idempotent_headers = {**headers, "Idempotency-Key": "manual-process-001"}
    first = await client.post(
        f"/api/v1/documents/{document_id}/process", headers=idempotent_headers
    )
    second = await client.post(
        f"/api/v1/documents/{document_id}/process", headers=idempotent_headers
    )
    assert first.status_code == second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]

    worker = DocumentJobWorker(
        app.state.container.sessions,
        StorageIntegrityProcessor(storage, 1024),
        max_attempts=2,
        retry_base_seconds=0,
    )
    assert await worker.run_once()
    async with app.state.container.sessions() as session:
        jobs = (
            await session.scalars(
                select(DocumentProcessingJobModel).where(
                    DocumentProcessingJobModel.business_id == business_id
                )
            )
        ).all()
        assert sum(job.status == "COMPLETED" for job in jobs) == 1
        assert sum(job.status == "PENDING" for job in jobs) == 1
        checks = (
            await session.scalars(
                select(DocumentDuplicateCheckModel).where(
                    DocumentDuplicateCheckModel.upload_session_id == duplicate_id
                )
            )
        ).all()
        assert len(checks) == 1
        files = (
            await session.scalars(
                select(DocumentFileModel).where(DocumentFileModel.business_id == business_id)
            )
        ).all()
        assert len(files) == 1
        documents = (
            await session.scalars(
                select(DocumentModel).where(DocumentModel.business_id == business_id)
            )
        ).all()
        assert len(documents) == 1


@pytest.mark.asyncio
async def test_upload_rejects_infected_file_and_fails_closed_when_scanner_unavailable(client, app):
    storage = MemoryObjectStorage()
    app.state.container.object_storage = storage
    auth = await _verified_login(client, app, "malware-owner@example.com")
    authorization = {"Authorization": f"Bearer {auth['access_token']}"}
    created = await client.post(
        "/api/v1/businesses",
        headers=authorization,
        json={"name": "Malware Co", "timezone": "Asia/Ho_Chi_Minh", "currency": "VND"},
    )
    headers = {**authorization, "X-Business-ID": created.json()["business_id"]}
    infected_id = UUID(await _begin_upload(client, headers, "infected.pdf", b"%PDF-1.7\nEICAR"))
    await _put_quarantine_object(app, storage, infected_id, b"%PDF-1.7\nEICAR")
    app.state.container.malware_scanner = InfectedMalwareScanner()
    infected = await client.post(
        f"/api/v1/documents/uploads/{infected_id}/complete", headers=headers
    )
    assert infected.status_code == 422
    assert infected.json()["error"]["code"] == "malware_detected"
    assert not any(key.startswith("accepted/") for key in storage.objects)

    unavailable_id = UUID(
        await _begin_upload(client, headers, "pending.pdf", b"%PDF-1.7\nclean-ish")
    )
    await _put_quarantine_object(app, storage, unavailable_id, b"%PDF-1.7\nclean-ish")
    app.state.container.malware_scanner = UnavailableTestScanner()
    unavailable = await client.post(
        f"/api/v1/documents/uploads/{unavailable_id}/complete", headers=headers
    )
    assert unavailable.status_code == 503
    async with app.state.container.sessions() as session:
        upload = await session.get(DocumentUploadSessionModel, unavailable_id)
        assert upload.status == "PENDING_UPLOAD"
        assert upload.completion_lease_until is None


async def _begin_upload(client, headers, filename: str, content: bytes) -> str:
    response = await client.post(
        "/api/v1/documents/uploads",
        headers=headers,
        json={
            "files": [
                {
                    "filename": filename,
                    "content_type": "application/pdf",
                    "size_bytes": len(content),
                }
            ]
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["uploads"][0]["upload_id"]


async def _put_quarantine_object(app, storage, upload_id: UUID, content: bytes) -> None:
    async with app.state.container.sessions() as session:
        upload = await session.get(DocumentUploadSessionModel, upload_id)
        storage.objects[upload.quarantine_object_key] = (
            content,
            upload.declared_content_type,
            "quarantine-v1",
        )


async def _verified_login(client, app, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register", json={"email": email, "password": "a-long-test-password"}
    )
    async with app.state.container.sessions() as session:
        user = await session.scalar(select(UserModel).where(UserModel.email_normalized == email))
        user.email_verified_at = datetime.now(UTC)
        await session.commit()
    login = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": "a-long-test-password"}
    )
    assert login.status_code == 200, login.text
    return login.json()
