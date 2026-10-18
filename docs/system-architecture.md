# Kiến trúc hệ thống

Modular monolith với Clean Architecture. Domain chỉ dùng thư viện chuẩn Python; application chỉ phụ thuộc domain và các port. FastAPI/Pydantic ở presentation; SQLAlchemy/httpx/OpenRouter ở infrastructure. `bootstrap.py` là composition root nối adapter vào use case, quản lý engine và HTTP client theo lifespan.

```mermaid
flowchart LR
    HTTP[API v0 demo + API v1 business] --> APP[Application use cases]
    APP --> DOMAIN[Domain transactions]
    APP --> PORTS[Application ports]
    DB[SQLAlchemy repository / unit of work] -. implements .-> PORTS
    LLM[OpenRouter LLM adapter] -. implements .-> PORTS
    OCR[OpenRouter OCR adapter] -. implements .-> PORTS
    HTTP --> DOC[Document API]
    DOC --> APP
    DOC --> JOB[Document job worker]
    DOC --> DB
    JOB --> DB
    DOC --> STORAGE[Private S3-compatible storage]
    DOC --> SCAN[ClamAV malware scanner]
    DB --> PG[(PostgreSQL 17)]
    LLM --> CLIENT[Shared OpenRouter HTTP client]
    OCR --> CLIENT
    CLIENT --> EXTERNAL[OpenRouter / configured models]
    BOOT[bootstrap.py] --> HTTP
    BOOT --> DB
    BOOT --> LLM
    BOOT --> OCR
```

## Persistence

`domain/transactions.py` chứa entity/invariants. `application/transactions.py` tạo/list/get transaction qua repository và unit-of-work port. SQLAlchemy adapter mở session, commit/rollback theo use case, ánh xạ ORM sang entity. Alembic quản lý schema; không tự tạo bảng khi app start.

Tiền là `Decimal` xuyên application/domain và `NUMERIC(20,4)` trong DB; schema từ chối JSON float. Timestamp bắt buộc có timezone; UUID là định danh transaction. Positive amount và kind có DB constraints. Danh sách có bounded offset pagination.

PostgreSQL là persistence chính cho business, accounting, document/version metadata và processing jobs. S3-compatible storage giữ source files; Compose tạo bucket local private/versioned, còn production IAM/encryption/retention policy cần được chốt riêng. SQLite trong kiểm thử không chứng minh tương đương PostgreSQL về numeric/timezone hoặc row-lock behavior. OCR metadata/extracted fields chưa được lưu vì P06 chưa triển khai.

## AI và thay provider

`application/ports/ocr.py` định nghĩa ABC `OCRService` và `OCRResult`; `application/ports/llm.py` định nghĩa ABC `LLMService` và `LLMResult`. Cả hai result kế thừa metadata chung từ `AIResult` trong `ports/ai.py`: `text`, `provider`, `model`, `input_tokens`, `output_tokens`. Result là dataclass immutable, kiểm tra kiểu dữ liệu và token counts không âm khi khởi tạo. `OCRResult.model` và usage có thể `None`; `LLMResult` yêu cầu model không rỗng.

`CompleteText` và `ExtractText` gọi port tương ứng, kiểm tra `isinstance` với đúng capability result; raw dict hoặc result sai capability bị chuyển thành lỗi provider HTTP 502. ABC buộc subclass triển khai method abstract, nhưng type annotations không tự kiểm tra kiểu trả về lúc chạy: DTO validation và guard ở use case bổ sung phần kiểm tra đó.

```text
application/ports/
  ai.py                              # AIResult metadata + validation
  ocr.py                             # OCRService ABC, OCRResult
  llm.py                             # LLMService ABC, LLMResult
infrastructure/ai/
  shared/openrouter_client.py        # HTTP transport, internal completion
  ocr/
    factory.py                       # create_ocr_service
    providers/openrouter.py          # OpenRouterOCRService
  llm/
    factory.py                       # create_llm_service
    providers/openrouter.py          # OpenRouterLLMService
```

Hai adapter OpenRouter dùng chung transport/pool nhưng có model và prompt riêng; ảnh chỉ sống tạm trong request. Shared client trả completion nội bộ infrastructure; mỗi adapter ánh xạ tường minh sang `OCRResult` hoặc `LLMResult`. SDK object/JSON của vendor không đi vào application. `bootstrap.py` gọi hai factory và quản lý lifecycle tài nguyên.

Đổi model trên cùng OpenRouter: chỉnh `LLM_MODEL` hoặc `OCR_MODEL`. Thêm provider:

1. Ví dụ OCR Datalab: thêm `infrastructure/ai/ocr/providers/datalab.py`, kế thừa `OCRService`, triển khai `extract(image, media_type) -> OCRResult`. Parse response của provider thành dữ liệu chuẩn; ánh xạ lỗi sang application errors, không để SDK response lọt vào use case.
2. Mở rộng provider settings/credentials trong `infrastructure/config.py` và `.env.example`.
3. Thêm nhánh trong `ocr/factory.py` cho OCR hoặc `llm/factory.py` cho LLM; truyền client/credential phù hợp. Cập nhật lifecycle trong `bootstrap.py` nếu provider cần client riêng. Không sửa module capability còn lại.
4. Viết contract test bằng HTTP giả lập; giữ nguyên use cases và API khi contract không đổi.

Ví dụ adapter OCR minh họa contract (không phải tích hợp Datalab thật; hàm `transcribe` được inject phải thực hiện HTTP/SDK, parse vendor response và ánh xạ lỗi):

```python
from collections.abc import Awaitable, Callable
from finpilot_ai_backend.application.ports.ocr import OCRResult, OCRService


class DatalabOCRService(OCRService):
    def __init__(self, transcribe: Callable[[bytes, str], Awaitable[str]]):
        self._transcribe = transcribe

    async def extract(self, image: bytes, media_type: str) -> OCRResult:
        text = await self._transcribe(image, media_type)
        return OCRResult(text=text, provider="datalab")
```

Không gán model/token giả cho provider không có thống kê LLM; `OCRResult` mặc định các field đó là `None`. Presentation dùng `OCRResponse` cho phép model `null` và `LLMResponse` yêu cầu model string, cùng kế thừa metadata từ `AIResponse`. OpenRouter tiếp tục trả model như trước.

Hiện cả hai provider chỉ nhận `openrouter`; chưa có Datalab adapter, credential setting hoặc factory branch. Không thể bật provider mới chỉ bằng biến môi trường. Không retry tự động các request AI có tính phí. Timeout, token và concurrency limit cấu hình được; concurrency là mỗi process, chưa phải quota toàn hệ thống.

## HTTP boundary và vận hành

Router/schema demo nằm trong `presentation/api/v0` và chỉ được mount ở local/test. V1 hiện có auth/business, accounting/configuration/opening balances, automation settings và document management/job routes; danh sách route đang triển khai nằm trong [hợp đồng API](api-v1-contracts.md). Production không mount business/AI routes v0, đồng thời tắt `/docs` và `/openapi.json`. AI extraction/suggestions, automation policy decisions và review queue chưa được triển khai. API lỗi có envelope `error.code`, `message`, `request_id`; header `X-Request-ID` hỗ trợ tra cứu. Không trả provider body hoặc input nhạy cảm trong lỗi.

V0 business/AI endpoints dùng shared demo key; v1 yêu cầu session và business authorization. Readiness kiểm tra truy cập bảng transactions, không gọi AI. V0 OCR nhận raw image binary và trả text; chưa parse receipt JSON hoặc persist dữ liệu AI. V1 lưu chứng từ trong S3-compatible object storage và dùng PostgreSQL processing jobs; worker hiện xác minh file/version/checksum để chuẩn bị P06, chưa chạy extraction. Jobs được enqueue trực tiếp trong cùng database transaction với document records; chưa có generic outbox dispatcher cho document events.
