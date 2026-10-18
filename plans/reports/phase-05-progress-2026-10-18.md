# P05 — Document Management & Processing Jobs progress

**Date:** 2026-10-18  
**Status:** Implementation present; acceptance remains pending real PostgreSQL and MinIO execution. No P06 extraction or accounting logic was added.

## Delivered

- Added tenant-scoped document upload sessions, documents, files, immutable versions, duplicate checks and durable processing jobs in Alembic revision `0010_document_management_jobs`.
- Added private S3-compatible object storage adapter with presigned upload, version-bound promotion/read/download, short-lived signed URLs, upload size/MIME/signature checks, SHA-256 verification, duplicate-file prevention and invoice-business-key HMAC contract for P06.
- Added fail-closed ClamAV `INSTREAM` scanner to upload completion. Scanner name is persisted; malware is rejected before accepted-object promotion. XML parser blocks unsafe declarations; image decoding has decompression limits.
- Added REST API for multi-file upload initialization/completion, tenant-scoped list/search/detail, signed download/preview, processing request/history and owner/chief retry. Staff can upload/read but cannot trigger/retry processing. Resource lookup always includes the active business.
- Added PostgreSQL worker claims with `SKIP LOCKED`, leases, monotonic fencing, timeout, bounded exponential retry, dead-letter state and retry audit. Document/file/version records and the initial preparation job commit atomically; the upload session is created earlier. P05 processor verifies immutable storage only and reports `ready_for_p06`; it does not claim extraction.
- Added Compose services for PostgreSQL, private versioned MinIO, ClamAV and workers. CI starts PostgreSQL and MinIO and requires `TEST_POSTGRES_URL` and `TEST_S3_*`; integration tests fail instead of skip when `CI=true`.

## API surface

- `POST /api/v1/documents/uploads`
- `POST /api/v1/documents/uploads/{upload_id}/complete`
- `GET /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `GET /api/v1/documents/{document_id}/download`
- `GET /api/v1/documents/{document_id}/download?inline=true` (PDF/JPEG/PNG preview mode)
- `POST /api/v1/documents/{document_id}/process`
- `GET /api/v1/documents/{document_id}/jobs`
- `POST /api/v1/document-jobs/{job_id}/retry`

OpenAPI is generated from the mounted FastAPI v1 router.

## Verification evidence

- Full suite: **146 passed, 16 skipped** (`uv run pytest -q`, 2026-10-18).
- P05-focused suite: **7 passed, 3 skipped** (`tests/test_documents.py`, `test_migrations.py`, `test_s3_storage_integration.py`, `test_postgres_document_jobs.py`). The three skips include external PostgreSQL/MinIO tests unavailable in this environment.
- `uv run ruff check src migrations tests`: pass.
- `uv run ruff format --check src migrations tests`: pass.
- `uv run python -m compileall -q src migrations`: pass.
- `uv run alembic heads`: `0010_document_management_jobs (head)`.
- `uv run alembic upgrade head` against a temporary SQLite migration-check database: pass. This is migration syntax/schema smoke evidence only, not PostgreSQL evidence.
- `docker compose config --quiet`: pass.
- No PostgreSQL or MinIO integration execution occurred locally: Docker Desktop engine connection failed and localhost service endpoints were unavailable. CI is configured to execute, but no CI run result is available in this session.

## Remaining acceptance gates

1. Run CI or a Docker-enabled environment to apply all migrations to PostgreSQL 17 and execute PostgreSQL job concurrency/fencing tests.
2. Execute the actual S3 adapter integration against MinIO, including presigned upload, version-bound promotion and signed download.
3. Exercise the ClamAV adapter against a running ClamAV service; current unit/API tests inject a fake scanner and CI does not start ClamAV. Confirm production bucket lifecycle/encryption/retention and runtime IAM permissions. Compose keeps the local bucket private and versioned; production policy is deployment-specific.
4. Add operational cleanup for expired quarantine objects/orphan accepted objects according to retention policy (G5); no retention period has been approved yet.
5. Add invoice-key matching after P06 extracts validated business fields. P05 currently provides the versioned HMAC fingerprint and schema, not invoice-level matching.
6. Align upload-initiation/completion and manual-retry idempotency with the API-wide contract: `POST /documents/uploads`, `POST /documents/uploads/{upload_id}/complete` and `POST /document-jobs/{job_id}/retry` do not currently require an `Idempotency-Key`; only the explicit document-processing request does.

P05 is **not accepted/completed**; acceptance requires the remaining evidence and operational gates above, including PostgreSQL/MinIO integration results and the ClamAV/runtime checks. P06 remains untouched.

## Progress sync-back
Phase05 and persistent P05/P05.1–P05.4 records remain **in-progress**: local implementation evidence does not complete external acceptance. Phase checklist [x] denotes implementation present only. P05.5 remains pending/deferred P06, including paid-provider ambiguity handling. DOC-008/009/014 extracted-data/history/confirmed-data integration remains pending P05/P06; preparation-only jobs do not complete DOC-007 or EXT-001/011. Existing P03/P04 statuses and dependency edges were preserved. P06 stays dependency-blocked until the planned P05 acceptance gates are resolved.

Dependency reconciliation: P05 aggregate now waits on the explicit pending `P05.acceptance` task after P05.4. Historical task P05.5 is owned by P06 and waits on P06.1, so deferred paid-AI work does not create a semantic P05/P06 dependency cycle. No P03/P04 records or dependency edges changed; no P05 record is completed.
