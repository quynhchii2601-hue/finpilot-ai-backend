# Phase 07 — Policy, review, auto và mode switching

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 12–20 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P04, P06.

## Key insights / Requirements
AUTO-001…012; AUTO-SW-001…009; REV-001…010; policy §9; AC-007…023.

## Architecture
Pure deterministic policy độc lập AI: ELIGIBLE/REVIEW_REQUIRED/BLOCKED; persist reason/source/config/policy versions, execution_status khác eligibility. HITL mọi suggestion qua review; auto vẫn review exceptions. Engine revalidate tại posting boundary.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/domain/automation.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/automation.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/reviews.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/automation.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/reviews.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/postgres/test_automation_races.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/integration/test_srs_modes.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_07>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] G4 chốt allowed types/maximum amount/required validation/review conditions/effective version với accountant. Chưa chốt thì auto disabled, không tự bịa threshold.
2. [ ] Validate all §9 conditions source/verified/missing/duplicates/accounts/balance/period/tax/warnings/amount; persist every evaluation + reason codes; BLOCKED không được approve bypass.
3. [ ] Review list/detail/edit/approve/reject/reprocess, owner only, expected source/suggestion revision, single-use reference; atomic approve+post hoặc persisted APPROVED binding revision, engine recheck; chống double approve.
4. [ ] Settings/mode confirm/history/decisions/exceptions/pause/resume; consent+MFA step-up+optimistic version; shared automation gate locks phase04. Active jobs recheck mode/policy before commit.
5. [ ] Enable auto không bulk approve/requeue old suggestions; chỉ explicit re-evaluate audited. Disable/pause không reverse posted. Auto persist method=AUTO actor=SYSTEM policy version; manual USER/approval ref; atomic audit/outbox.

## Tests / Success criteria
AC007–023 riêng từng case; two modes independent; approve/reject/edit races; policy/mode/pause/close vs post PG barriers; eligible stale decision không post; retry no duplicate business event. No MFA step-up→cannot enable auto. New policy cannot bypass accounting validations.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.
