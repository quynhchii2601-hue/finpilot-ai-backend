# Phase 04 — Accounting Engine, posting và GL/TB

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status in_progress; effort 15–24 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P03.foundation (không chờ P03.finalize).

## Key insights / Requirements
ACC-001…023; ACC-024 gated P2; AC-009,011,024…027; §29,33.

## Architecture
Accounting Engine writer duy nhất. Decimal/Numeric(20,4), base-currency-only trước FX gate. Posted journal/lines append-only; reversal là journal mới, lifecycle REVERSED suy từ append-only link. Original và reversal đều tham gia ledger theo accounting_date/fiscal_period; posted_at chỉ audit/cutoff. Không lọc chỉ status POSTED làm mất original. MVP đọc ledger trực tiếp; balance snapshots derived/rebuildable.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/domain/accounting.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/accounting/posting.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/accounting/ledger.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/database/accounting_models.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/accounting.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/postgres/test_posting_concurrency.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/postgres/test_ledger_integrity.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_04>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] Model journal/lines/posting_records/adjustments; debit xor credit/nonnegative/active account/cùng business/config/kỳ; tổng Debit=Credit. State DRAFT/REVIEW_REQUIRED/APPROVED/POSTED/REJECTED/REVERSED; posting_method AUTO/MANUAL_APPROVAL tách actor SYSTEM/USER.
2. [ ] Khóa toàn cục: business automation/config gate→fiscal_period→semantic source identity→suggestion/review/journal (UUID sort nếu nhiều rows). Mode/settings/pause/config changes và close dùng cùng protocol. Trong transaction đọc lại onboarding/mode/policy/source/account/approval revisions trước ghi.
3. [ ] Unique receipt business+operation+Idempotency-Key với canonical payload digest: same hash replay response, khác hash 409. Unique semantic business+source_type+source_id+operation_kind+allocation chống hai keys cùng nghiệp vụ; không unique document tuyệt đối vì một chứng từ có nhiều nghiệp vụ hợp lệ.
4. [ ] Atomic lines+posting_record+audit+outbox; fault rollback toàn bộ; commit rồi mất response retry trả journal cũ. DB guard ngăn UPDATE/DELETE posted header/lines và audit; runtime role không tắt guard; no direct AI/router/repository alternate posting.
5. [ ] Reversal/correction approved/reference, kỳ mở, unique reversal identity, locks original; không rewrite amount. Period close dùng shared period lock, validate consistency/audit, block future posting; reopen chưa hỗ trợ khi chưa đặc tả.
6. [ ] GL/TB/journal list business+period/pagination/drilldown; opening đúng một lần, reversal giữ original. Derived snapshots có cutoff/rebuild và reconciliation, không thành source of truth thứ hai.

## Tests / Success criteria
PG17 races same/different keys/same source, crash after commit before response, close/pause/mode vs post, approve vs edit, concurrent reversal. Raw SQL posted/audit mutation fails; one semantic posting/no partial rows/exact totals. Không I/O vendor trong locks; deadlock retry bounded. DBA superuser là đặc quyền vận hành cần audit, không tuyên bố chống DBA tuyệt đối.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit amendments: opening, reversal, dates, identity
- OPENING_CONFIRM scoped exception như P03; test verified owner/config validity, exact balance, zero-confirm receipt without monetary journal và replay. Normal posting vẫn require completed onboarding.
- Posted header/lines không update. REVERSED là lifecycle suy ra từ append-only reversal link/event, không UPDATE original status; return derived status qua query/API.
- `accounting_date`/effective_date + fiscal_period quyết định kỳ GL/TB/report; posted_at chỉ audit và consistent cutoff. Late post vào kỳ mở cũ và reversal kỳ sau phải vào đúng kỳ; opening phân biệt initial balance, không tính turnover.
- Semantic operation_kind/allocation identity là immutable business-event key do server derive, client không tự đổi để né dedupe. Test khác Idempotency-Key + fake allocation cho cùng event chỉ một posting.
- P04 tạo transactional outbox schema/port + atomic audit/receipt trước P05 dispatcher; P02 đã có security audit. Tests raw SQL DELETE/UPDATE/cascade guards trên header/lines/audit và append-only reversal vẫn hợp lệ.
