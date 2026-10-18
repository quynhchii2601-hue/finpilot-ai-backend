# Phase 03 — Cấu hình, opening và onboarding

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status in-progress (foundation slice only); effort 8–13 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P02.

## Key insights / Requirements
CONFIG-001…008; AUTO-001…006,010,011; AC-001…006; opening balances §7 không có mã riêng.

## Architecture
Config version/effective date, chart/accounts/fiscal years/periods. Opening import draft nonzero xác nhận qua Accounting Engine04 thành một opening journal bất biến; zero dùng confirmation receipt không có monetary journal. opening_balances chỉ provenance, không cộng độc lập vào ledger. Phase03 đóng bridge opening sau04; không đánh dấu complete trước đó.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/domain/accounting_configuration.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/onboarding.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/opening_balances.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/onboarding.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/integration/test_onboarding.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_03>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] G1/G2 chốt regime/chart/base currency/rounding/period/report với accountant; chỉ expose implemented/tested catalog; unsupported currency/regime bị từ chối.
2. [ ] Build config versions/allowed edits/account hierarchy/fiscal date validation; không sửa version đã dùng trên posted data hoặc tự hồi tố config.
3. [ ] CSV/XLSX opening import dry-run row errors, precision/scale/amount caps, account active, Debit=Credit; row/file cap, zip-bomb/formula/external link protection. Không đoán opening từ hóa đơn.
4. [ ] Confirm opening unique business+scope, gọi engine04 một lần; sau confirm cấm PUT sửa, corrections dùng journal liên kết audit. Zero opening phải xác nhận rõ.
5. [ ] Default HUMAN_IN_THE_LOOP, auto_post_enabled=false; user chọn mode explicit + consent version/time/user; FULL_AUTO lưu mode selection/consent pending capability; chỉ enable auto sau MFA+policy07 ready. Complete onboarding atomic khi đủ business/config/opening/mode; draft resume.

## Tests / Success criteria
AC001–006; incomplete config/unsupported catalog, unbalanced/import errors/zero confirm; concurrent complete; confirmed opening immutable, ledger count exactly once. Auth/business/onboarding/configuration routes và OPENING_CONFIRM có allowlist rõ để hoàn tất thiết lập; ordinary posting vẫn bị onboarding guard chặn.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Milestones không tạo dependency vòng
- P03.foundation (bước 1–3): config/chart/accounts/periods và opening draft, sau P02. Gate G1 chặn nghiệp vụ tương ứng; không chặn auth.
- P04 tiêu thụ P03.foundation, KHÔNG chờ P03 parent complete.
- P03.finalize (bước 4–5): sau P04; gọi OPENING_CONFIRM rồi complete onboarding. P03 parent chỉ complete sau finalize.
- OPENING_CONFIRM là exception scope hẹp của onboarding guard: verified owner + valid approved config + balanced confirmed opening batch; engine không đòi onboarding complete cho riêng operation này. Ordinary/manual/auto posting luôn cần onboarding completed.
- Zero opening: immutable zero-confirm receipt, không tạo journal lines số 0 (trái debit-xor-credit); idempotent và unique opening scope. Opening monetary journal chỉ có khi batch nonzero; opening không tính vào turnover.
- Mode FULL_AUTO được lưu selection+consent pending capability; chưa bật auto_post_enabled cho đến MFA+policy07 ready. HITL foundation có thể nghiệm thu trước07; onboarding không đợi07 để tránh vòng.



## Execution status (2026-10-18)

P03 remains in progress because final opening posting and onboarding completion depend on P04. Implemented foundation includes migration `0006_onboarding_automation.py` and `0008_accounting_opening_foundation.py`; onboarding status and optimistic-versioned draft APIs; automation settings/history; versioned accounting configuration/catalog schemas; configurable VND precision, rounding and fiscal-year fields; fiscal periods with lock state; and opening-balance CSV/XLSX import, validation, DRAFT edits, zero-balance confirmation, and tenant-scoped listing. Opening balances are not posted before P04. Composite foreign keys enforce that configurations, fiscal periods and opening batches cannot cross business boundaries.

G1 remains `PENDING_BUSINESS_APPROVAL`: no regime, chart of accounts, or report template is preselected or seeded. Rounding and fiscal-year decisions also remain pending the accountant. The schema supports versioned catalogs and templates without activating unapproved values. G2 defaults to VND and uses PostgreSQL NUMERIC/Python Decimal; foreign currency remains outside MVP. Opening batches remain drafts, enforce balanced totals, expected-version updates and open-period checks, and support a zero-opening receipt. Account catalog validity cannot be finally certified until G1 is approved; posting and atomic idempotent confirmation wait for P04.

Validation on 2026-10-18: full suite **139 passed, 0 failed, 0 skipped**, migrations 0001 through 0008 applied on PostgreSQL 17.11. PostgreSQL concurrency tests include onboarding draft conflicts and concurrent same-scope opening import. P03 foundation is ready for accountant review and P04 consumption; P03 cannot be marked complete until the approved rules/catalog and P04 posting bridge are delivered.
