# Roadmap

## 2026-10-17 — Nền tảng MVP đã triển khai, đang xác minh

- Clean layers, composition root, async PostgreSQL repository/unit of work và migration transactions.
- API `/api/v0`: transactions create/list/get, LLM completion, OCR transcription, liveness/readiness.
- Port OCR/LLM độc lập; OpenRouter adapter, provider/model settings, timeout/token/concurrency limits.
- Demo API key, image validation, stable errors/request IDs, Docker Compose và tài liệu setup.
- Kiểm tra hiện tại sau refactor: 84 tests passed, 1 skipped trong 6,90 giây; lint/format cho 50 files, compile/build đạt. Compose config hợp lệ khi dựng base. CI lint/format/compile/tests đã thêm. PostgreSQL/container smoke test và real AI call chưa xác minh do Docker daemon chưa khả dụng và chưa dùng key AI thật.

## Bước tiếp theo cho demo

Refactor capability OCR/LLM đã triển khai và qua kiểm tra tự động: ABC/result riêng, metadata immutable có validation, provider packages và factory độc lập, ánh xạ output trong adapter, guard runtime trong use case. OCR cho phép model/usage không có; LLM vẫn yêu cầu model. Chưa tích hợp Datalab; final review đang thực hiện.

Chạy migration và transaction round trip trên PostgreSQL thật; kiểm tra completion/OCR với model và key dự kiến. Chốt dữ liệu mẫu, giới hạn ngân sách AI và nơi host demo. Các endpoint hiện chưa cung cấp workflow tài chính đầy đủ.

## Sau demo, theo nhu cầu đã xác nhận

1. Users/authentication, ownership theo tenant, account/category, audit trail và idempotency khi tạo transaction.
2. Receipt extraction có schema, validation và người dùng xác nhận; lưu ảnh qua object-storage port nếu cần, metadata JSONB khi có truy vấn rõ ràng.
3. Rate limits, AI cost metering/budget, observability, backup/restore và deployment automation. CI đã có PostgreSQL integration; cần xác nhận kết quả chạy thực tế.
4. Provider OCR chuyên dụng hoặc LLM khác qua adapter/config/factory; background jobs khi độ trễ và độ tin cậy yêu cầu.

Chưa đặt lịch cho ledger kế toán, vector database hoặc microservices; chỉ thêm khi nghiệp vụ chứng minh cần.
