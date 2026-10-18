# FinPilot AI Backend

Backend cho ứng dụng tài chính: **Python 3.13 + FastAPI + PostgreSQL 17**, quản lý dependency bằng **uv**. Clean Architecture dạng modular monolith; OCR và LLM có port riêng để thay provider độc lập. API v1 hiện có auth/business, kế toán, onboarding, automation settings và quản lý chứng từ/jobs. API demo v0 chỉ được mount trong môi trường local/test.

## Chạy local trên Windows / PowerShell

Cần Python 3.13, uv và Docker Desktop đang chạy Linux containers. Tại thư mục repository:

```powershell
Copy-Item .env.example .env
uv sync
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Điền chuỗi vừa tạo vào `DEMO_API_KEY` trong `.env`; điền `OPENROUTER_API_KEY` nếu muốn gọi AI. Không commit `.env`.

```powershell
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn finpilot_ai_backend.main:create_app --factory --reload
```

Mở [Swagger UI](http://127.0.0.1:8000/docs) để xem các route v1 và v0 đang mount. V0 dùng demo key qua **Authorize**; v1 dùng bearer session và business scope. Health routes public. Thiếu OpenRouter key chỉ làm các API AI v0 không sẵn sàng.

Chạy cả stack bằng Docker sau khi chuẩn bị `.env`:

```powershell
docker compose up --build -d
```

Compose chạy migration trước API; API và PostgreSQL chỉ bind `127.0.0.1`. Xem [hướng dẫn triển khai](docs/deployment-guide.md).

## Vì sao chọn PostgreSQL?

| Database | Cân nhắc cho FinPilot |
| --- | --- |
| **PostgreSQL 17 — chọn cho MVP** | Giao dịch dữ liệu, constraints và mô hình quan hệ phù hợp transactions, users, accounts, categories. `numeric` lưu số tiền chính xác. |
| MongoDB | Hợp document linh hoạt; với mô hình tài chính dự kiến có nhiều quan hệ, chưa có lợi ích đủ rõ để thêm một database khác. |
| SQLite | Tiện test/local không cần server; không thay thế kiểm thử PostgreSQL về numeric, timezone, migration và concurrency. |

Tiền dùng Python `Decimal` và DB `NUMERIC(20,4)`: tối đa 16 chữ số nguyên, 4 chữ số thập phân; API yêu cầu số dương, dưới `10^16`. Gửi `amount` dưới dạng **JSON string** như `"150000.0000"`; JSON float bị từ chối để tránh sai số. API trả Decimal dạng string. Xem [PostgreSQL numeric](https://www.postgresql.org/docs/current/datatype-numeric.html).

V0 OCR chỉ xử lý ảnh trong request và chưa lưu metadata OCR. V1 có luồng upload chứng từ vào private S3-compatible storage, lưu file/version/checksum và tạo preparation job; AI extraction và dữ liệu đã xác nhận chưa được triển khai.

## Tổ chức code

```text
src/finpilot_ai_backend/
  domain/                   # Entity transaction, invariants, domain errors
  application/
    accounting/engine.py    # Validate và post journal qua accounting engine
    documents.py             # File validation và fingerprint helper
    document_jobs.py         # Worker claims, retry và xử lý preparation job
    ports/
      ai.py                 # AIResult: metadata chung, immutable + validation
      llm.py                # LLMService ABC + LLMResult
      ocr.py                # OCRService ABC + OCRResult
      persistence.py        # Repository, unit of work
    transactions.py         # Create/list/get use cases
    ai.py                   # CompleteText, ExtractText
  infrastructure/
    database/               # SQLAlchemy models, repositories, unit of work
    ai/
      shared/openrouter_client.py # Transport OpenRouter dùng chung
      llm/
        factory.py          # Chọn LLM provider
        providers/openrouter.py
      ocr/
        factory.py          # Chọn OCR provider
        providers/openrouter.py
    config.py               # Settings đọc .env
  presentation/api/
    v0/                     # Routers và Pydantic request/response schemas
    v1/                     # Auth, business, accounting, onboarding, documents/jobs
    dependencies.py         # Composition access + demo API key
    errors.py               # Stable error envelope
    image_input.py          # Giới hạn và kiểm tra ảnh thực
  bootstrap.py              # Gọi factories, quản lý lifespan resources
  main.py                   # FastAPI application factory
  workers/                  # Email outbox và document processing workers
migrations/versions/        # Alembic migration, không create_all khi khởi động
tests/                      # Domain, use cases, adapters, API
docs/
```

Đọc [kiến trúc và cách thêm provider](docs/system-architecture.md), [hợp đồng API v1](docs/api-v1-contracts.md), [quy ước code](docs/code-standards.md), [roadmap](docs/development-roadmap.md).

## API v0

API demo v0 chỉ được mount trong local/test. Production không mount các business/AI routes v0 và tắt `/docs` cùng `/openapi.json`. API v1 có health, authentication, business/onboarding, accounting/opening balances, automation settings và document upload/storage/jobs. AI extraction và AI accounting suggestions chưa được triển khai. Xem [hợp đồng API v1](docs/api-v1-contracts.md) để phân biệt route hiện có với các route định hướng.

Business endpoints v0 dùng header `X-API-Key`.

| Method | Path | Chức năng |
| --- | --- | --- |
| GET | `/api/v0/health/live` | Process hoạt động; public |
| GET | `/api/v0/health/ready` | Truy vấn DB và kiểm tra bảng transactions; public, không kiểm tra AI |
| POST | `/api/v0/transactions` | Tạo transaction |
| GET | `/api/v0/transactions?limit=20&offset=0` | Danh sách; limit 1–100, offset 0–10000 |
| GET | `/api/v0/transactions/{id}` | Lấy theo UUID |
| POST | `/api/v0/llm/completions` | Prompt text, không lưu lịch sử chat |
| POST | `/api/v0/ocr/extractions` | Ảnh nhị phân trực tiếp, trả văn bản OCR |

Ví dụ PowerShell (nhập cùng demo key đã lưu trong `.env`):

```powershell
$demoKey = Read-Host 'DEMO_API_KEY'
$headers = @{ 'X-API-Key' = $demoKey }
$body = @{
    amount = '150000.0000'
    currency = 'VND'
    kind = 'expense'
    description = 'Demo transaction'
    occurred_at = '2026-10-17T10:30:00+07:00'
} | ConvertTo-Json
$transaction = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v0/transactions' -Headers $headers -ContentType 'application/json' -Body $body
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v0/transactions/$($transaction.id)" -Headers $headers
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v0/transactions?limit=20&offset=0' -Headers $headers

$prompt = @{ prompt = 'Explain a monthly budget in Vietnamese.' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v0/llm/completions' -Headers $headers -ContentType 'application/json' -Body $prompt

curl.exe -X POST 'http://127.0.0.1:8000/api/v0/ocr/extractions' -H "X-API-Key: $demoKey" -H 'Content-Type: image/jpeg' --data-binary '@receipt.jpg'
```

OCR nhận JPEG/PNG/WebP, mặc định tối đa 8 MiB và 20 megapixels; kiểm tra định dạng ảnh thực, từ chối ảnh động. Gửi raw body, **không dùng multipart/form-data**. Ảnh được chuyển thành data URL khi gửi OpenRouter theo [hướng dẫn vision](https://openrouter.ai/blog/tutorials/send-image-to-llm/). Kết quả `{text, provider, model, input_tokens, output_tokens}` là nội dung AI chưa đáng tin: hiện chỉ chép văn bản, chưa bóc receipt thành schema và không tự tạo transaction. Structured receipt extraction sẽ cần [structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs), validation nghiệp vụ và màn hình xác nhận.

## Cấu hình AI

`LLM_PROVIDER` và `OCR_PROVIDER` độc lập, hiện chỉ hỗ trợ `openrouter`. `LLM_MODEL` và `OCR_MODEL` có thể chọn khác nhau. Mẫu `.env` dùng [`google/gemini-2.5-flash`](https://openrouter.ai/google/gemini-2.5-flash); kiểm tra model/vision support và quyền tài khoản trước demo. Đổi provider cần adapter trong module capability, cấu hình credential và nhánh trong factory tương ứng; `bootstrap.py` gọi hai factory và quản lý client, không sửa domain/use cases.

OCR adapter thực hiện `OCRService.extract(...) -> OCRResult`; LLM adapter thực hiện `LLMService.complete(...) -> LLMResult`. Mỗi adapter phải ánh xạ response vendor sang result chuẩn, không trả raw JSON. Các result kế thừa metadata `AIResult`, là dataclass immutable có validation dữ liệu; use case còn kiểm tra đúng loại result lúc chạy, trả lỗi provider `502` nếu adapter trả dict hoặc sai capability. ABC yêu cầu triển khai method; type annotations tự chúng không kiểm tra kết quả lúc chạy.

`OCRResult.model` và token counts có thể `None` cho provider OCR tài liệu không cung cấp thông tin LLM; API `OCRResponse` biểu diễn bằng `null`. `LLMResult` và API `LLMResponse` yêu cầu model string; hai response kế thừa metadata từ `AIResponse`. OpenRouter vẫn trả model và token usage như trước (usage không có thì `null`). Datalab mới là hướng mở rộng, **chưa có adapter hoặc cấu hình `datalab` được hỗ trợ**; xem [ví dụ thêm provider](docs/system-architecture.md#ai-và-thay-provider).

`AI_TIMEOUT_SECONDS`, `AI_MAX_OUTPUT_TOKENS`, `AI_MAX_CONCURRENT_REQUESTS`, `OCR_MAX_IMAGE_BYTES` giới hạn tài nguyên mỗi process. Không tự retry request AI có tính phí. Chưa có rate limit theo người dùng hoặc tổng ngân sách.

## Kiểm tra và giới hạn MVP

```powershell
uv run ruff check src migrations tests
uv run ruff format --check src migrations tests
uv run pytest
uv run python -m compileall -q src migrations
```

P05 local validation ngày 2026-10-18: **146 passed, 16 skipped** toàn bộ suite; P05-focused suite có **7 passed, 3 skipped**. Ruff, compileall, Alembic head và migration smoke test trên SQLite đạt. PostgreSQL/MinIO P05 acceptance chưa chạy trong môi trường local; CI đã cấu hình PostgreSQL và MinIO nhưng chưa có kết quả CI trong phiên này. Xem [P05 progress report](plans/reports/phase-05-progress-2026-10-18.md) để biết các giới hạn.

Test không gọi AI trả phí. PostgreSQL/MinIO integration tests yêu cầu `TEST_POSTGRES_URL` và `TEST_S3_*`; chúng không được tính là đã xác minh chỉ vì CI workflow đã cấu hình. Chưa gọi OpenRouter bằng key thật. Trước demo, chạy migration, transaction round trip, document upload/download qua MinIO và ClamAV scan trên các fixture không chứa dữ liệu thật.

`DEMO_API_KEY` chỉ dành cho API v0 demo single-tenant; không dùng làm đăng nhập hoặc tenant authorization. V1 có authentication và business-scoped authorization. Trước public production vẫn cần HTTPS/reverse proxy, secret and runtime-role review, rate limits, AI budget, backup/restore, monitoring và policy storage/retention. Posting kế toán bị chặn đến khi G1/G2 được phê duyệt; xem [hợp đồng API v1](docs/api-v1-contracts.md).
