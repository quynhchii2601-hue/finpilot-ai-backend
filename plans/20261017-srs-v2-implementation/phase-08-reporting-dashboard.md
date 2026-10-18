# Phase 08 — Reports, dashboard và notifications

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 12–20 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P04, P07.

## Key insights / Requirements
RPT-001…015; DASH-001…008; NOTI-001…006; AC-027…029.

## Architecture
Deterministic template/rule versions; posted journal including original+reversal/opening exactly once. Consistent REPEATABLE READ snapshot hoặc immutable materialized inputs/cutoff; persist source IDs/versions/contributions lineage. Confirmed snapshot/export immutable; new posting creates new draft.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/domain/reporting.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/reporting.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/dashboard.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/notifications.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/reports/exporters.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/reports.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/dashboard.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/notifications.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/postgres/test_report_snapshots.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_08>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] G1 chốt report P0/golden dataset: GL/TB và bộ mẫu tài chính cơ bản được chọn. Không tuyên bố cashflow/notes/AR/AP đầy đủ nếu chưa đủ dimensions/rules. Catalog chỉ implemented/tested; advanced scope backlog.
2. [ ] Mapping accounts→report lines/sign/rounding/formulas; cross-check deterministic; missing critical data blocks confirm. Async generations status/idempotency, history/draft vs confirmed, actor/time/version.
3. [ ] Persist consistent input cutoff/config/template versions/line values/lineage source→journal→report; mỗi contribution có amount. Export đọc chính snapshot, không query live khác cutoff. FULL_AUTO không tự confirm/close/publish.
4. [ ] PDF tiếng Việt và Excel exact amounts, formula injection defense; private artifact hash/download TTL/audit. Confirmed data DB guarded không UPDATE/DELETE.
5. [ ] Dashboard posted-only period KPIs/chart/AI jobs/auto-vs-manual/pending/recent/alerts; cache key business+period+ledger version, outbox invalidation. Dự kiến vs chính thức label/data rõ.
6. [ ] Notification outbox consumer dedupe processed/review/post/blocked/report/failure; list/read/unread/filter API bổ sung, business scope; email khi cần. Audit §44 immutable theo phase04.

## Tests / Success criteria
AC027–029 golden opening+normal+adjustment+reversal+closed-period; post/report race no mixed snapshot; confirmed/export unchanged after posting; additive lineage sum v? formula graph reconstruct; PDF Unicode/Excel precision; cache isolation; duplicate event notification. Report confirmation khác period close, cả hai là explicit user controls.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit amendments: period và lineage
Filter accounting/effective_date+fiscal_period, posted_at chỉ input snapshot cutoff/audit. Golden tests late posting kỳ mở trước, reversal kỳ sau, opening excluded turnover. Additive report line có contribution sum reconciliation; formula/sign/rounding/ratio lines có persisted calculation graph (operands/rule/rounding versions) reconstruct kết quả, không buộc sum mọi node. Confirm/export bất biến với graph và source IDs/version.
