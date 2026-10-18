# AI capability modules test report

- `uv run pytest`: **84 passed, 1 skipped**, 6.77 seconds; 85 collected, no warnings.
- `uv run ruff check tests`: passed.
- `uv run ruff format --check tests`: passed; five test files formatted.
- Production files unchanged by test task.

Updated existing adapter imports to capability provider modules and shared transport. Recording OCR now implements OCRService and returns OCRResult.

Added contract checks: abstract services cannot instantiate; adapters produce distinct normalized OCRResult/LLMResult; normalized results are frozen and reject invalid provider/model/token metadata; LLM requires model; dedicated OCR can omit model/token usage and API v0 serializes nulls; raw/base/cross-capability outputs fail with sanitized 502; independent factories honor configured OCR/LLM models; OpenAPI exposes nullable OCR model and required string LLM model with correct endpoint response schemas.

Existing domain, SQLite transaction API, rollback, Alembic, image validation, OpenRouter payload/error/deadline tests still pass. No paid AI request or Datalab implementation used.

PostgreSQL integration remains skipped without TEST_POSTGRES_URL; no claim of real PostgreSQL verification.

Unresolved questions: none.
