# Phase 02 — Auth, MFA và business isolation

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status completed; effort 10–16 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P01.

## Key insights / Requirements
AUTH-001...011; BUS-001...009; AC-001,002.

## Architecture
Users→user_business_access→business; one business supports multiple member accounts, each membership has exactly one role: business_owner, chief_accountant, accounting_staff. Owner manages members and authorizes FULL_AUTO; Chief Accountant controls accounting operations; Staff prepares drafts and handles granted tasks. Enforce business scope + role permission on every operation. User selected JWT access token + opaque rotating refresh token (G3, 2026-10-18): asymmetric JWT signature, short access lifetime, validate issuer/audience/algorithm; persist refresh hashes only, one-time rotation and family revoke on replay. Browser/client refresh-token protection and production key management remain deployment decisions.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/domain/auth.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/auth.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/business.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/security.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/auth.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/businesses.py` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/dependencies.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/integration/test_auth_business.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_02>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] Tạo users/sessions/email verification/password_reset_tokens/access/onboarding_progress; email unique chuẩn hóa. Password hash adapter hỗ trợ Python3.13; reset/verify tokens hash, single-use, expiry.
2. [ ] Implement register/login/logout/refresh/me/forgot/reset/verify. Refresh rotation/reuse detection, logout/reset revoke sessions; rate-limit IP+identifier đa process, chống account enumeration; security audit.
3. [ ] MFA enrollment/challenge/recovery và step-up trước bật automation quan trọng; seed encrypted, recovery codes hash; mail port + test adapter + provider gate G3.
4. [ ] Business create/current/update + atomic onboarding draft; Owner invites/lists/changes roles/revokes members; enforce the SRS 3.1 RBAC matrix across nested resources/jobs/exports/objects/notifications and cross-business FKs. Support admin has no implicit accounting access.

## Tests / Success criteria
Three-role permission matrix plus 2 users/2 businesses matrix get/list/write/nested/guess UUID; invitation acceptance, role change/revocation; expired/revoked/reset token replay/concurrent refresh; rate-limit đa process; MFA bypass; incomplete onboarding bị chặn. Không dùng demo API key làm user auth; không log token/password/seed.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit amendments: bearer token security
G3 selection: JWT Bearer access + opaque refresh rotation. Pin RS256, issuer, audience and expiration; keep access claims minimal and verify session state on every request. Store only refresh hashes, rotate transactionally, revoke family on replay, and never log or place tokens in URLs. Web clients need protected refresh-token storage, XSS controls and exact CORS origins. Production RSA key management and client-origin configuration remain release gates.


## Execution status

P02 implementation is **completed**. See [P02 evidence report](reports/phase-02-progress.md) and [acceptance report](reports/p02-p03-acceptance-2026-10-18.md). PostgreSQL and mock-provider requirements passed; no real email was sent per the user's instruction. Future Document/Job/Export/Notification modules are not claimed as implemented or tested.

Business routes are implemented for company creation/current-company lookup and profile update, member listing, invitation issue/acceptance/revocation, role changes, and access revocation. The APIs enforce verified-email requirements, the centralized role matrix for member management, membership scoping through `X-Business-ID`, last-owner protection, duplicate-invitation prevention, encrypted invitation outbox payloads, and audit events. SQLite API tests cover the three roles in one company, invitation replay/mismatch/revocation, member permission denial, foreign business IDs, and last-owner protection. P03 foundation routes add business-scoped onboarding status/draft and automation mode selection; see phase 03.

P02 implementation is complete. Deployment must provide the production secrets and exact origins listed in the acceptance report. Resend live delivery was intentionally not attempted; the provider adapter/worker and delivery cases are verified with mock HTTP. Tenant isolation for Document/Job/Export/Notification is deferred to those phases and is not claimed here. Validation: 139 passed, 0 failed, 0 skipped on PostgreSQL 17.11.


## Execution status (2026-10-18)

P02 completed on 2026-10-18: authentication, MFA, business roles, encrypted email outbox/Resend adapter and worker, concurrency coverage, cookie/CSRF and key-rotation foundations. Validation: **139 passed, 0 failed, 0 skipped** with PostgreSQL 17.11 and Alembic head `0008_accounting_opening`. Real email was not sent as requested; HTTP mock tests cover provider requests and worker outcomes.
