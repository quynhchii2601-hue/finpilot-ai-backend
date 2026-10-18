# Phase 01 — Gates, contracts và nền tảng

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 6–10 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: không.

## Key insights / Requirements
SRS §3,24–35; mọi API §35 và supplementary API.

## Architecture
Giữ Python3.13/FastAPI/SQLAlchemy async/PG17/Alembic/uv; domain không framework, application qua ports, composition root hiện có. V1 độc lập v0. Không thêm microservices/CQRS/DI framework. User xác nhận 17/10/2026 regime và bộ mẫu báo cáo đầu tiên chưa chốt; G1 chặn rules/templates, không chặn auth/tenant foundation.

## Affected files (dự kiến khi implementation)
- **modify** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/main.py` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/bootstrap.py` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/config.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/router.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/docs/api-v1-contracts.md` — deliverable module trong steps.
- **modify** `E:/FINTECH/finpilot-ai-backend/.env.example` — deliverable module trong steps.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [x] Inventory mọi method/path §35: schemas, error envelope, business scope, P0/P1/P2 owner; Decimal-string/timezone/date, bounded pagination, request ID, 202+job URL, expected_version/409, Idempotency-Key/digest.
2. [x] Bổ sung contracts SRS cần nhưng §35 thiếu: verify/reset password/MFA, dashboard/profile, notifications/read, document download/history/reprocess; ghi rõ supplementary APIs.
3. [x] Alembic tăng dần, không sửa 0001; legacy transactions giữ riêng/unassigned; v1 không đọc được. Không suy owner/account/journal từ income/expense. Tắt v0 business routes ở production v1 hoặc tách demo service/database.
4. [x] Ghi owner, điều kiện đóng và phase áp dụng cho G1–G7; chưa cần đóng mọi gate để hoàn tất foundation. G1 chặn accounting rules/templates, không chặn auth. Chuẩn hóa quy trình supported catalogs và golden dataset. Lên kế hoạch sinh client FE trong P09/G6 từ OpenAPI thật sau khi schemas được implement; không generate từ routes mục tiêu. Ghi nhận PG persistent jobs/outbox là phương án ưu tiên, chưa triển khai worker ở P01.

## Tests / Success criteria
API inventory và error/schema regressions; Decimal reject float; migration v0 hiện trạng không bị sửa; v0/v1 không bypass. Existing authentication/validation plus request ID behavior; 403/409/429 được kiểm tra khi các endpoints P02/P04/P07 tồn tại. CORS preflight hỗ trợ PUT/PATCH/DELETE và session/CSRF/idempotency headers trên exact allowed origins; wildcard origins bị từ chối.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.

## Audit amendments: foundational services
P01 định nghĩa AuditPort/OutboxPort và envelopes/event IDs; P02 tạo append-only audit/security schema và writer; P04 tạo transactional outbox + idempotency tables/ports và engine publisher trong cùng DB transaction. P05 chỉ thêm dispatcher/worker/consumers, không là dependency vòng của P04. Tạo `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/audit.py`, `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/outbox.py`; P02/P04 tạo adapters/migrations tương ứng.

## Current status / Handoff
P01 và P01.1–P01.4 completed; phases 02–10 pending. Contract/gate ownership/golden dataset workflow đã ghi; G1–G7 chưa đóng và chưa tạo golden accounting dataset đầy đủ. FE client deferred P09/G6 và sẽ sinh từ OpenAPI thực. P02 đã được mở dependency. Code review ban đầu 8/10; findings đã xử lý, recheck xác nhận 0 critical.
