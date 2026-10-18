# Chạy demo và triển khai

## Local

Theo [README](../README.md) để tạo `.env`, chạy `uv sync`, sinh demo key, khởi động PostgreSQL và migrate. Python 3.13 và uv cần có trong PATH; Docker Desktop phải chạy Linux containers.

`.env.example` dùng database local với credential chỉ dành cho máy phát triển. Nếu đổi `POSTGRES_PASSWORD` cho Compose, đồng bộ password trong `DATABASE_URL` khi chạy API trực tiếp trên host. Compose tự dùng hostname `db` cho container migrate/API. Với volume DB đã tồn tại, đổi biến password không đổi password role đã khởi tạo: thực hiện đổi credential qua quy trình quản trị DB.

## Docker Compose

```powershell
Copy-Item .env.example .env
# Chỉnh DEMO_API_KEY và OPENROUTER_API_KEY trong .env trước khi chạy.
docker compose up --build -d
docker compose ps
docker compose logs --tail 100 api
curl.exe 'http://127.0.0.1:8000/api/v0/health/live'
curl.exe 'http://127.0.0.1:8000/api/v0/health/ready'
```

DB health check hoàn thành trước migration; API chỉ chạy sau migration thành công. Migration được chạy bằng `alembic upgrade head`; không có startup `create_all`. Dữ liệu PostgreSQL nằm trong named volume `postgres_data`.

```powershell
docker compose down
```

Lệnh trên giữ dữ liệu volume. API bind `127.0.0.1:8000`, DB bind `127.0.0.1:5432`. Truy cập từ Internet cần reverse proxy/tunnel được cấu hình riêng.

## Kiểm tra trước demo

1. Health/live trả 200; health/ready trả 200 sau khi migrate. Readiness chỉ kiểm tra DB/schema hiện tại, không xác minh OpenRouter.
2. Tạo rồi lấy transaction trên PostgreSQL bằng ví dụ README; kiểm tra amount dạng chuỗi và timestamp có timezone.
3. Kiểm tra business endpoint từ chối key sai; giữ demo key ở backend/demo client có kiểm soát.
4. Nếu dùng AI: kiểm tra account balance, model vision support, gọi một prompt và một ảnh mẫu không chứa dữ liệu thực; các request này có thể tính phí.

Latest P05 local validation on 2026-10-18: full suite **146 passed, 16 skipped**; P05-focused suite **7 passed, 3 skipped**. PostgreSQL/MinIO P05 integration tests were not executed locally; see the [P05 progress report](../plans/reports/phase-05-progress-2026-10-18.md). The CI workflow provisions PostgreSQL and MinIO, but no CI run result is recorded here. No paid AI request was made.

## Trước khi mở cho người dùng công khai

Demo key v0 dùng chung là single tenant, không có identity hoặc ownership theo người dùng; không mở API v0 ra public. V1 đã có authentication và business-scoped authorization cho các module đã triển khai. Trước production vẫn cần cấu hình HTTPS reverse proxy, rate limits, hạn mức/ngân sách AI, secret management, backup/restore DB, monitoring và production storage/IAM/retention policy. `AI_MAX_CONCURRENT_REQUESTS` chỉ giới hạn mỗi process, không kiểm soát chi phí tổng.

Đặt `ENVIRONMENT=production` để tắt Swagger/OpenAPI; chỉnh `CORS_ORIGINS` thành danh sách origin frontend thực. CORS không thay thế authentication. Đổi credential local mẫu và đưa DB ra khỏi public access; có thể bỏ publish port DB khi chỉ các container cần truy cập.
