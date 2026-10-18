# Phase 10 — Kiểm định, vận hành và nghiệm thu

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 8–14 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P02, P03, P04, P05, P06, P07, P08, P09.

## Key insights / Requirements
SRS §41–50, XIII,XIV; toàn bộ P0 và AC001–029.

## Architecture
CI đã có PostgreSQL17 service + alembic upgrade + TEST_POSTGRES_URL; mở rộng PG races/integrity, không xây CI từ số 0. Deploy migration job→API/worker→smoke; HTTPS/private storage/encryption/logs/traces/metrics redacted; backup/restore rehearsal.

## Affected files (dự kiến khi implementation)
- **modify** `E:/FINTECH/finpilot-ai-backend/.github/workflows/checks.yml` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/tests/test_migrations.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/postgres/test_business_isolation.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/acceptance/test_srs_acceptance.py` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/docs/deployment-guide.md` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/docs/system-architecture.md` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/docs/development-roadmap.md` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/docs/project-changelog.md` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/pyproject.toml` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/uv.lock` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_10>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] Lint/format/compile/unit/integration/contract/PG migration+race; golden dataset accountant review; all P0 trace rows evidence. Commands: uv run ruff check src migrations tests; uv run ruff format --check src migrations tests; uv run pytest; uv run python -m compileall -q src migrations; uv run alembic upgrade head on test PG.
2. [ ] E2E XIV two modes + AC001–029, crash before/after vendor/commit/outbox, provider down/DLQ/manual recovery; ledger consistency/no partial state/no data loss.
3. [ ] G7 chốt workload/dataset/concurrency, measure ordinary API p95<500ms excluding AI/long jobs. Reports lớn async, dashboard EXPLAIN/cache invalidation/pagination; chưa chốt tải thì chưa thể claim p95.
4. [ ] G5 chốt RPO/RTO/retention/residency; encrypted backup+restore thật isolated PG/storage; verify totals/lineage/snapshots, measure recovery vs target.
5. [ ] No public v0; HTTPS/secure session/CORS/CSRF/secret rotation/AI spend caps/malware checks/dependency+image scans; alerts queue lag/error/ledger mismatch; graceful shutdown. Runbook expand-contract migrations; rollback app không destructive downgrade ledger.
6. [ ] Update deployment/architecture/code standards/roadmap khi implementation thật; nghiệm thu accountant+FE owner+operations. P1/P2 deferred rõ owner/gate; không claim all SRS complete.

## Tests / Success criteria
Artifacts actual test/load/restore/E2E report; every DoD item evidenced. Không đã chạy baseline test trong phiên planning. Security negative ownership matrix/export/job/object; audit completeness & DB guards; no sensitive logs. RPO/RTO chưa chốt→không nghiệm thu DR.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit regression gate
Chạy các regression đã thêm P02/03/04/05/08: cross-origin cookie/login CSRF; OPENING_CONFIRM guard+zero receipt; shared lock races; immutable reversal link; accounting_date kỳ cũ/reversal kỳ sau/opening turnover; server-derived identity chống fake allocation; immutable object late overwrite; worker fencing late completion; formula lineage graph reconstruct.
