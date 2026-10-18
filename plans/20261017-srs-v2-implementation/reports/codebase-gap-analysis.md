# Phân tích chênh lệch codebase ↔ SRS v2

Ngày 17/10/2026; read-only inspection, chưa chạy baseline tests trong phiên lập kế hoạch. Nguồn: README, docs/code-standards.md, docs/system-architecture.md, docs/SRS.md; source/main/bootstrap/domain/application/ports/database/API và tests/migrations/CI. File development-rules.md và .claude/scripts/set-active-plan.cjs không tồn tại; dùng code-standards, không tạo trạng thái active giả.

| Hạng mục | Evidence hiện có | Chênh lệch / phase |
|---|---|---|
| Stack/kiến trúc | `src/finpilot_ai_backend/{domain,application,infrastructure,presentation}`, bootstrap.py; pyproject Python≥3.13/FastAPI/SQLAlchemy/asyncpg/Alembic/uv | Giữ layering, thêm module trách nhiệm rõ, không rewrite; P01 |
| API | presentation/api/v0/router.py, transactions.py, ai.py, schemas.py; main.py | `/api/v0` health/create-list-get transaction/raw LLM/raw OCR; chưa contracts §35 v1; P01/P02…08 |
| Auth | presentation/api/dependencies.py require_api_key dùng shared DEMO_API_KEY | Không users/session/email/MFA/business ownership; shared data demo bypass nếu public v1; P01/02 |
| CORS | main.py chỉ allow GET/POST, Content-Type/X-API-Key | V1 PUT/PATCH/DELETE/auth/CSRF + FE origin phải chốt; P01/02/09 |
| Persistence | infrastructure/database/models.py TransactionModel: UUID, amount Numeric(20,4), kind, currency, description, timezone dates; migrations/versions/0001_create_transactions.py | Không business_id/accounts/ledger/config; legacy income/expense không đủ làm journal; giữ isolated, không tự assign; P01/03/04 |
| UoW | application/ports/persistence.py; infrastructure/database/unit_of_work.py | Có repository + transaction boundary reuse; cần scoped repositories/locks/receipt/outbox/audit; P02…08 |
| Money | Decimal/string API, Numeric(20,4), timezone validation | Có nền tảng; thiếu double-entry balance/accounts/period/currency policy/opening; G2/P04 |
| AI | application/ports/ocr.py, llm.py, ai.py; capability factories/providers OpenRouter; shared transport | OCRResult/LLMResult immutable validated, ports độc lập tốt; chưa XML/PDF pipeline/structured extraction/source version/suggestion/history/usage persisted; P05/06 |
| AI retry | docs/code-standards.md không tự retry request AI có phí | Khi thêm background jobs cần bounded attempts và ambiguous outcome state, không vô tình đổi thành paid blind retry; P05/06 |
| Documents/storage | image_input.py kiểm PNG/JPEG/WebP binary size/pixels; ảnh tồn tại tạm request | SRS PDF/XML/PNG/JPG, private object storage/files/versions/malware/duplicates/signed URLs hoàn toàn cần thêm; P05 |
| Jobs | Chưa queue/Redis/worker persistent | Add background_jobs/outbox/leases/DLQ/recovery; không tự thêm nhiều hạ tầng; P05 |
| Accounting | TransactionUseCases chỉ create/list/get | Không Accounting Engine/COA/GL/TB/posting/reversal/period close/review/policy; P03/04/07 |
| Reporting | Chưa report calculation/snapshots/export/lineage | Xây deterministic engine có G1 regime/templates, P08; dashboard/notifications P08 |
| FE | Không Next/React app trong repo | FE handoff riêng G6/P09, mọi FE IDs và routes vẫn được truy vết; backend complete chưa product complete |
| Tests | test_transactions/ai/ai_contracts/migrations; SQLite và optional PG exact money/timezone test | Không chứng minh races/tenant isolation/ledger invariants; thêm PG17 concurrency/constraints và golden dataset; P10 |
| CI | .github/workflows/checks.yml có postgres:17-alpine service, Alembic upgrade head, TEST_POSTGRES_URL, lint/format/compile/pytest | Đã có PG CI, cần mở rộng meaningful PG races/migrations/guards; không claim pipeline xanh nếu chưa chạy |
| Advanced | Không recon/connectors/Copilot/billing | P1/P2 backlog với contracts/acceptance/dependencies, không quảng cáo connector active |

## Migration / compatibility
Thêm revisions mới, không sửa 0001. Chọn schema/table separation legacy trước v1; nếu rename legacy table phải điều chỉnh v0 adapter trong demo deploy/test có kiểm soát. Không backfill owner/COA/posting không có provenance. V1 runtime credential tách demo. Expand-contract deploy và backup trước migration; rollback app dùng compatible schema, không destructive downgrade ledger production.

## Dữ liệu / database target
SRS §30 mọi nhóm bảng được mapping traceability: auth/business/config/opening P02/03, accounting P04, documents/jobs P05, AI P06, automation/review P07, reports/notifications/audit P08; transactions/recon/copilot/integrations/billing deferred ở backlog. Audit nền tảng P02/P04 xuyên mọi phase, không đợi P08 mới ghi. Bổ sung email verification/MFA/token/outbox/idempotency records khi cần contract; dùng business-scoped FK/unique và optimistic version. Không lạm dụng JSONB thay schema/domain invariants.

## Evidence giới hạn
README có kết quả test lịch sử; không lấy làm kết quả kiểm định phiên này. Test hiện có không đủ chứng minh SRS. Chưa gọi provider thật, chưa test load/restore/concurrency bằng công cụ trong lượt planning. Research là local code/design proposal; không xác nhận chế độ pháp lý hoặc mẫu báo cáo được chấp thuận.
