# Khảo sát Platform và API

Ngày: 2026-10-17. Phương pháp: đọc repository, không gọi AI thật hoặc chạy lại tests.

| Thành phần | Evidence | Khoảng thiếu so với SRS |
| --- | --- | --- |
| Auth | `presentation/api/dependencies.py` dùng shared X-API-Key | Users, session expiry/revocation, verification/reset, rate limiter và MFA |
| Tenant | `infrastructure/database/models.py`, `repositories.py` chưa business scope | Tenant context tin cậy, ownership mọi resource, composite constraints và worker scope |
| API | `main.py`, `presentation/api/v0/` | `/api/v1` contracts, CORS PUT/PATCH/DELETE, session/CSRF theo transport lựa chọn |
| Persistence | `migrations/versions/0001_create_transactions.py` | Migrations theo module; không gán dữ liệu demo cũ tùy tiện |
| Documents | `presentation/api/image_input.py` kiểm tra ảnh; request chưa persist | PDF/XML, private storage, upload session/quarantine, malware scan, metadata/version/checksum, signed URLs |
| AI | `application/ai.py`, ports OCR/LLM độc lập | Structured extraction, validation, source/prompt/model versions, accounting suggestion, usage budget |
| Jobs | `bootstrap.py`, `compose.yaml` chỉ API/DB/migration | Durable workers, lease, retry/DLQ, outbox, shared quota |
| CI | `.github/workflows/checks.yml` đã có PostgreSQL 17, migration, TEST_POSTGRES_URL | Mở rộng tenant/races/constraints/backfill; không cần dựng lại CI từ đầu |
| Frontend | Backend không có package.json/app frontend | Handoff và E2E xuyên repository; backend hoàn tất không đồng nghĩa hoàn thành SRS toàn sản phẩm |

## Rủi ro và hướng xử lý

- V0 shared demo key có thể bypass v1 tenant isolation: tắt v0 trên production hoặc cô lập DB/demo deployment, không chỉ bảo vệ v1.
- Upload, DB và queue không cùng transaction: upload sessions, quarantine, outbox và orphan cleanup.
- AI paid request có thể timeout sau khi provider đã xử lý: lưu attempt/ambiguous state và budget; không hứa exactly-once phía provider. Posting phải chống trùng bằng DB constraints.
- Private signed URLs cần ownership check khi phát hành, TTL và audit; không public source files.
- Không ghi thông tin tài chính, prompt hay secrets vào ordinary logs.
- `docs/development-rules.md` và `.claude/rules/development-rules.md` không tồn tại; áp dụng `docs/code-standards.md` và hướng dẫn có trong `AGENT.md`. Không tạo đường dẫn cấu hình giả.
- `.claude/scripts/set-active-plan.cjs` không tồn tại; bàn giao bằng đường dẫn plan tuyệt đối, không tuyên bố đã kích hoạt hook.

## Dependency đề xuất

Contracts/baseline → auth/business/tenant → accounts/periods/posting nền/opening balances/onboarding → document jobs/extraction → suggestion/policy/review/posting đầy đủ → reporting/dashboard/notifications → frontend acceptance và release hardening. Reconciliation/connectors/copilot/billing/multi-business giữ backlog P1/P2 rõ ràng.
