# Phase 05 — Chứng từ, storage và jobs/outbox

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](../reports/backend-srs-gap-analysis-2026-10-18.md) · [Gates/Risks](decisions-and-risks.md). P0; status **in-progress; implementation present; acceptance pending PostgreSQL/MinIO execution**; effort 10–16 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P02, P04.

## Key insights / Requirements
DOC-001…014; EXT-001,011; §41–45.

## Architecture
ObjectStorage port S3-compatible private. Source file được upload vào quarantine, scan fail-closed bằng ClamAV rồi promote thành accepted object version bất biến; extracted/confirmed data versioning thuộc P06 và chưa có. PostgreSQL durable document jobs use SKIP LOCKED claim, leases/fencing/reclaim/bounded retry/backoff/dead-letter; no exactly-once promise cho paid AI.

## Affected files (implementation hiện có; acceptance chưa đạt)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/object_storage.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/documents.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/document_jobs.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/storage/s3.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/workers/document_jobs.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/documents.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/test_documents.py` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/compose.yaml` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/0010_document_management_jobs.py` — revision hiện có; PostgreSQL migration execution còn pending.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/database/document_models.py` — persistence cho documents/jobs.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/malware_scanner.py` — scanner contract.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/malware/clamav.py` — fail-closed ClamAV adapter.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/test_postgres_document_jobs.py` — real PostgreSQL claim/fencing acceptance, chưa chạy tại môi trường này.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/test_s3_storage_integration.py` — real MinIO adapter acceptance, chưa chạy tại môi trường này.
- **delete**: không dự kiến.

## Implementation steps / Todo
Các mục [x] dưới đây ghi implementation đã có, không là acceptance sign-off; P05 vẫn in-progress. Acceptance PostgreSQL/MinIO và các phần shared/deferred được liệt kê riêng.
1. [x] Multi-upload init/complete; business-scoped random keys, SHA-256, expiry, MIME/signature/size checks for PDF/XML/PNG/JPG; completion reclaim lease.
2. [x] ClamAV fail-closed scan, XML XXE disabled, image decompression limits, version-bound quarantine promotion, private object access and short-lived signed download/preview URLs.
3. [x] Persist tenant-scoped documents/files/versions/duplicate_checks. Exact duplicate SHA-256 is enforced per business; versioned HMAC invoice business-key helper is ready for P06. No invoice key is inferred before extraction.
4. [x] Atomic document + initial job creation; PostgreSQL SKIP LOCKED claims, fencing/reclaim, timeout, bounded exponential retry, dead-letter and audited manual retry. Generic processor contract remains P06-ready.
5. [ ] AI provider attempts, extraction, billing ambiguity and AI output provenance are P06, not implemented in P05.

## Tests / Success criteria
Local evidence on 2026-10-18: full suite **146 passed, 16 skipped**; P05-focused suite **7 passed, 3 skipped**; Ruff check/format, compileall, Alembic head and SQLite migration upgrade pass. Malware/MIME/size/XXE, duplicate, tenant/RBAC, retry API/worker and fake-storage integrity have local unit/API coverage. PostgreSQL SKIP LOCKED/reclaim/stale-worker fencing and MinIO S3 adapter behavior are covered by configured integration tests but were not executed locally; the three P05 integration skips fail when `CI=true` lacks service configuration. Actual PostgreSQL/MinIO execution remains an acceptance gate because Docker Desktop was unavailable; see [P05 progress report](../reports/phase-05-progress-2026-10-18.md).

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit amendments: immutable object và worker fencing
- Upload dùng presigned POST chỉ đến quarantine key. Complete scan checksum/object version rồi copy/promote đúng source version sang accepted object version bất biến; late upload vào quarantine dù URL còn TTL không đổi accepted file (race test overwrite-before-promotion). Production runtime-role restrictions against accepted-object overwrite/delete remain a deployment gate; Compose credentials are development-only. Any future extraction/download must bind exact accepted version+checksum.
- Job claim dùng monotonic fencing token/current claim generation; mọi completion/progress/source write CAS current token+source version. Worker A hết lease, B reclaim/finish, A trả muộn không overwrite job/extraction/source. Test slow A after B success. Lease alone không đủ.
- P05 stores document-preparation jobs directly in PostgreSQL in the same transaction as document/version creation; workers claim that job table. It does not currently dispatch document work through the P04 accounting outbox or add a generic outbox dispatcher.

## Task scope reconciliation
P05 aggregate chờ `P05.acceptance` sau P05.4; acceptance task vẫn pending PostgreSQL/MinIO và các operational gates. P05.5 giữ ID lịch sử nhưng owner chuyển P06, chờ P06.1: paid AI không còn là prerequisite ngược của P05. Các dependency P03/P04 giữ nguyên. Đây chỉ là tách scope, không đánh dấu P05 accepted/completed.

## Shared scope / Remaining acceptance
- DOC-008/009/014 và PATCH extracted-data/verify/history nghiệp vụ vẫn pending P05/P06 integration; immutable file version hiện có chưa là extracted-data edit history.
- DOC-006 hiện chỉ có exact-file duplicate + invoice-key helper; so trùng thông tin nghiệp vụ cần P06 validated extraction. DOC-007/EXT-001/011 chưa có AI extraction execution: job hiện là DOCUMENT_PREPARATION, không gọi provider.
- Orphan/quarantine cleanup theo approved G5, production retention/encryption/runtime IAM còn pending; không suy từ private/versioned MinIO thành production policy đã kiểm chứng.
- Chạy PostgreSQL migration + claim/reclaim/fencing/concurrency và S3 adapter against MinIO; CI configuration không là CI execution evidence. Chưa hoàn tất các gates này thì không complete P05 hoặc unblock P06 aggregate dependency.
