# Code review — Clean Architecture MVP

Reviewed domain, application ports/use cases, composition root, SQLAlchemy persistence, API v0, OpenRouter adapters, image validation, migrations, tests, Docker/Compose and CI.

## Critical / high findings

None identified in reviewed implementation. No blocking code change requested for the stated single-workspace demo scope.

## Verified by inspection

- Finance amounts remain `Decimal` through API, domain and PostgreSQL `NUMERIC(20,4)`; fractional JSON floats rejected. Domain range/scale fits column precision.
- API requires aware timestamps; PostgreSQL columns preserve instants using timezone-aware types.
- All transactions and AI routes require the configured demo API key; missing configuration fails closed. Health routes intentionally public.
- Per-use-case unit of work commits explicitly, rolls back remaining transaction state and closes its session, including failure paths.
- OCR upload checks stream size, supported MIME, decoded format, pixel count, animation and truncated image data before provider invocation.
- Shared OpenRouter client bounds concurrent paid requests and total upstream duration, releases capacity on failure, and sanitizes upstream errors. Incomplete completions rejected.
- OCR/LLM ports, models and provider selection independent; new adapters require infrastructure/config/composition edits without changing domain or application use cases.
- Docker migration dependency precedes API startup; runtime user unprivileged; local ports bind loopback.

## Validation limits / follow-up

- Existing validation supplied by parent: **42 passed, 1 skipped**, lint/format/compile successful. Review did not repeat those checks.
- Local PostgreSQL integration test remains skipped without `TEST_POSTGRES_URL`; Docker daemon unavailable. SQLite cannot validate production decimal precision or non-UTC timestamp round trips: its numeric adapter uses floating point and drops offsets. Reviewed the follow-up CI change: PostgreSQL 17 service now provisions a dedicated test database, runs Alembic migrations, and supplies `TEST_POSTGRES_URL` to pytest so the precision/timezone round trip executes in CI. Configuration addresses the coverage gap; await an actual successful CI run before claiming PostgreSQL runtime verification.
- Container build/start and paid OpenRouter requests not executed. Mock tests validate request structure and failure handling, not credentials, current model availability or provider behavior.

## Unresolved questions

None requiring a product decision for the current MVP scope.
