# Quy ước code

- Python 3.13, package `src/finpilot_ai_backend`; module Python dùng `snake_case` để import tự nhiên. Tài liệu dùng kebab-case.
- Domain không import FastAPI, Pydantic, SQLAlchemy, httpx hoặc settings. Application phụ thuộc port, không phụ thuộc adapter.
- HTTP validation/schema ở presentation; invariants nghiệp vụ trong domain. Không đặt logic nghiệp vụ trong router hoặc ORM model.
- I/O dùng async. Khởi tạo client/engine tại composition root, đóng bằng lifespan. Dùng repository + unit of work để kiểm soát transaction; không commit trong router.
- Số tiền dùng `Decimal` từ chuỗi; không chuyển qua float. Thời điểm có timezone; không mặc định suy đoán timezone cho input.
- Adapter chuyển lỗi vendor thành application errors. Không log prompt, ảnh, API key hoặc response body của provider. Không tự retry request AI có tính phí.
- AI adapter kế thừa ABC của capability và ánh xạ response sang `OCRResult` hoặc `LLMResult` đã validate; không trả raw vendor JSON. Kết quả immutable. OCR có thể không có model/token; không chế thống kê. Type annotations không kiểm tra runtime: giữ DTO validation và guard đúng result trong use case.
- Provider đặt trong `infrastructure/ai/{ocr,llm}/providers/`, đăng ký ở factory cùng capability; dùng `shared/` cho transport thực sự dùng chung, không gộp logic OCR vào LLM adapter.
- Mỗi API version có router/schema riêng. Thay đổi contract phải đánh giá tương thích; version ứng dụng `0.1.0` độc lập với prefix API `v0`.
- Thay schema DB bằng Alembic migration. Không sửa migration đã chạy trên môi trường chia sẻ; thêm migration mới.
- Test domain và use cases độc lập infrastructure. Contract test AI dùng mock transport; không dùng key thật trong CI. SQLite không thay thế PostgreSQL integration test.
- Không commit `.env`, credential hoặc dữ liệu tài chính thực. Thêm biến môi trường mới phải cập nhật `.env.example` và tài liệu.

Trước khi bàn giao:

```powershell
uv run ruff check src migrations tests
uv run ruff format --check src migrations tests
uv run pytest
uv run python -m compileall -q src migrations
```

Chạy thêm kiểm tra PostgreSQL/migration khi thay persistence. Giữ `uv.lock` đồng bộ với `pyproject.toml`; ưu tiên module nhỏ, rõ trách nhiệm thay vì framework DI/CQRS mới cho MVP.
