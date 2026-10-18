# Phase 09 — Frontend handoff và tích hợp API thật

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 12–22 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P01, P02, P03, P05, P06, P07, P08.

## Key insights / Requirements
AUTO-FE-001…010; FE-001…016; all screens/routes/components §5–27; DoD8–9.

## Architecture
Repo không có FE; G6 cần repository/owner trước triển khai. Stack §24 là recommended, chưa chốt: Next.js/TS/React/Tailwind/shadcn/TanStack Query+Table/RHF/Zod/Recharts/PDF viewer/generated client. Không tạo FE tùy tiện trong backend. Product MVP không done chỉ vì API xong.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/docs/frontend-api-handoff.md` — deliverable module trong steps.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] Generate client từ OpenAPI, auth cookie/CSRF/CORS cùng backend; Decimal-string không parseFloat tính tiền, timezone/date/409 versions/job polling.
2. [ ] Public / /login /register /forgot-password /reset-password + email verification/MFA/profile. Onboarding /business /accounting /opening-balances /automation /confirmation: validation/draft resume/explicit opening-or-zero/mode consent/guard.
3. [ ] AUTO-FE radio cards human default; difference/workflow/policy warnings/FullAuto consent checkbox/final summary/settings switch+confirmation+history/current mode; không hứa bỏ accountant.
4. [ ] P0 /dashboard /documents /documents/[id] /accounting/suggestions /accounting/review /accounting/journal-entries /accounting/accounts /accounting/general-ledger /accounting/trial-balance /reports /reports/[id] /notifications /settings/profile /settings/business /settings/accounting /settings/automation. Preview/history/duplicate, review edit/approve/reject/reprocess, reversal/period-close confirmation, report drilldown/confirm/export/history.
5. [ ] AppShell/Sidebar/Header/Breadcrumbs/PageTitle/UserMenu; DataTable/FilterBar/SearchBar/DateRangePicker/CurrencyDisplay/StatusBadge/FileUploader/PDFViewer/ConfirmDialog/LoadingSkeleton/EmptyState/ErrorState/NotificationBell; JournalEntryEditor/AccountSelector/DebitCreditTable/DocumentReviewPanel/AccountingSuggestionCard/ApprovalActions/LedgerTable/ReportViewer/ReportExportMenu; automation components §26.
6. [ ] Vietnamese/responsive desktop+tablet/mobile basic; loading/empty/error/401/403/409/429/failed-job states, server pagination and stale edits. Backlog routes /transactions /reconciliation /copilot /integrations /billing capability-gated, không hiện active khi chưa backend.
7. [ ] E2E API thật PG cho AC001–029/two modes/switch, no mock acceptance; keyboard/labels/tablet/mobile. FE implement paths tuyệt đối cập nhật sau G6; không ghi placeholder là file hiện có.

## Tests / Success criteria
G6 chưa chốt FE_ROOT nên chưa thể liệt kê absolute FE implementation paths. Owner bổ sung <FE_ROOT>/app, components, generated/api, tests/e2e trước implementation. Không client secrets/AI keys, cookie sessions no token localStorage; route guard chỉ UX, backend enforce. Backend handoff done không đủ product DoD.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.
