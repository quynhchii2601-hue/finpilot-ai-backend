# Changelog

## P02/P03 foundation ? 2026-10-18

- Added auth/MFA/business membership workflows for `BUSINESS_OWNER`, `CHIEF_ACCOUNTANT`, and `ACCOUNTING_STAFF`, including rotating JWT/refresh sessions, production refresh cookies/CSRF and JWT key IDs/key-ring rotation support.
- Added encrypted email outbox and Resend provider adapter/worker with retries, dead-letter state and idempotency key handling. Verification, reset and invitation templates are supported. External delivery was not attempted; the user requested simulated provider testing.
- Added versioned accounting configuration/catalog, fiscal-period schema and DRAFT opening-balance import/edit/zero confirmation. G1 regime/catalog and G2 rounding/fiscal business rules remain pending accountant approval. Posting waits for P04.
- PostgreSQL 17.11 migrations 0001 through 0008 applied successfully; full suite: 139 passed, 0 failed, 0 skipped. See [acceptance evidence](../plans/20261017-srs-v2-implementation/reports/p02-p03-acceptance-2026-10-18.md).

## Unreleased ? AI capability refactor ? 2026-10-17

- Separated OCR and LLM service ports/results by capability; adapters map vendor responses to application result types.
- Added independent provider factories and lifecycle management in bootstrap.
- Added OCR/LLM model settings and resource limits. Datalab remains unsupported.
- At that earlier revision, PostgreSQL/container runtime and paid AI requests had not been verified; PostgreSQL verification is recorded in the 2026-10-18 entry above.

## 0.1.0 ? 2026-10-17

- Initial FastAPI/Python 3.13 modular monolith, PostgreSQL/SQLAlchemy/Alembic foundation, demo transaction and AI APIs, OpenRouter adapters, health checks, Docker and GitHub Actions.
- Historical verification at release: 42 passed, 1 PostgreSQL-dependent test skipped. PostgreSQL execution was later verified as recorded above.
