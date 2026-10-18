# Backend verification

- Command: `uv run pytest`
- Final parent verification: **42 passed, 1 skipped**, 4.36 seconds; 43 collected.
- Formatting/lint: `uv run ruff check tests --fix` and `uv run ruff format tests` completed.
- No production code or project configuration changed by this test task.

## Coverage

- Domain Decimal precision, positive/range limits, nonfinite values, tiny exponent, timezone requirement.
- Real async SQLite API create/get/list, persistence, pagination, invalid payloads, missing UUID, shared-key authorization, fail-closed missing key, public health.
- Real SQLAlchemy unit-of-work rollback with and without exceptions.
- Actual Alembic upgrade, metadata schema comparison, downgrade against a unique temporary SQLite database.
- OpenRouter via `httpx.MockTransport`: independent OCR/LLM models, image base64 payload, endpoint/authorization/output limits, token usage, invalid/incomplete response rejection, sanitized upstream errors/timeouts, missing configuration, total deadline and capacity recovery.
- OCR raw image success, corrupted/empty body, wrong MIME, unsupported MIME, upload size; invalid images never call provider.
- Readiness reports unavailable when migration table is missing; liveness remains available.
- `.env` disabled and process settings cleared in ordinary test fixtures; no live paid AI calls.

## Limits

- PostgreSQL integration skipped because `TEST_POSTGRES_URL` is absent. Optional test expects a dedicated database migrated to head; creates a unique transaction, verifies maximum money precision and timezone instant, deletes only that transaction UUID. Does not drop tables.
- SQLite checks do not prove PostgreSQL Numeric/timezone behavior or container deployment.
- Alembic deprecation warnings resolved with `path_separator = os`; final run has no warnings.
- No Docker or real OpenRouter smoke test performed here.

Unresolved questions: none.
