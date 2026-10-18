---
title: "Finpilot Clean Architecture MVP"
description: "Python backend with PostgreSQL persistence and replaceable OCR/LLM providers."
status: implemented
priority: P1
effort: 1d
branch: main
tags: [backend, python, fastapi, postgres, clean-architecture, ai]
created: 2026-10-17
---

# Scope and decisions

Practical modular monolith using Python 3.13, FastAPI, uv and PostgreSQL 17. Public contract starts at `/api/v0`. Exact money uses Decimal and NUMERIC(20,4), JSON decimal strings and timezone-aware timestamps. PostgreSQL is the production target; SQLite tests do not replace PostgreSQL integration checks. JSONB metadata and object storage remain future options.

Domain stays independent of frameworks, persistence, configuration and AI vendors. Application use cases depend on explicit ports. Infrastructure implements ports; bootstrap composes them. Python modules use snake_case for importability.

# Implemented layout

```text
src/finpilot_ai_backend/
  main.py                       # FastAPI factory
  bootstrap.py                  # Composition, factories, resource lifespan
  domain/                       # Transactions, invariants, errors
  application/
    ports/                      # Persistence/unit-of-work, OCR and LLM
    transactions.py             # Create/list/get transactions
    ai.py                       # CompleteText, ExtractText
    errors.py
  infrastructure/
    config.py                   # Validated .env settings
    database/                   # Models, repositories, unit of work
    ai/                         # Shared transport + separate OpenRouter adapters
  presentation/api/
    v0/                         # Versioned routes and schemas
    dependencies.py             # Container and demo API key
    errors.py                   # Error envelope
    image_input.py              # Raw-image validation/limits
migrations/versions/             # Alembic, no startup create_all
tests/
docs/
```

# Implementation checklist

- [x] Foundation: dependencies, uv lockfile, async FastAPI stack and development tools; retain package/src layout.
- [x] Domain/application: UUID, positive Decimal amount, income/expense, currency, description, aware timestamps; create/list/get; bounded pagination; separate OCR and LLM ports.
- [x] Persistence: async sessions, unit-of-work commit/rollback, numeric constraints, initial Alembic migration.
- [x] AI: independent provider/model settings, OpenRouter adapters, shared HTTP transport, bounded requests, mapped errors, no automatic retry of paid requests.
- [x] OCR: raw binary JPEG/PNG/WebP body, actual-image validation, byte/pixel limits, data URL upstream. Transcription only; no structured receipt extraction or automatic persistence.
- [x] LLM: bounded plain prompt completion, response/model/token metadata; stateless.
- [x] HTTP: `/api/v0/transactions` POST/GET, `/{id}` GET, `/llm/completions` POST, `/ocr/extractions` POST; public health/live and health/ready. Business routes require X-API-Key; missing configuration returns 503, invalid key returns 401.
- [x] Operations: secret-free environment template, Dockerfile, Compose with PostgreSQL health checks and migration prerequisite, loopback port bindings.
- [x] Documentation: Vietnamese setup, DB tradeoffs, actual API payloads, architecture/provider extension, deployment and MVP boundaries.
- [x] Automated verification: 42 tests passed, 1 skipped; lint/format/compile/build passed; Compose config validated; CI added.
- [x] Final architectural/security review: no critical/high findings; see ../reports/code-review.md.
- [ ] External verification: PostgreSQL/container smoke tests pending because Docker daemon is unavailable. CI now provisions PostgreSQL 17, migrates it and enables TEST_POSTGRES_URL integration; no CI execution or paid AI call verified here.

# MVP boundaries and acceptance

Demo shared API key is a single-tenant gate, not end-user identity. OCR image bytes are transient; outputs are untrusted text. No receipt schema, accounting ledger, user ownership, OAuth/JWT, broker, Redis, background jobs, vector DB or microservices yet. Public users require HTTPS, authentication/ownership, rate limits/budgets and backup operations first.

After environment setup and migration, validate PostgreSQL round trip and configured OpenRouter calls. Swapping vendor requires adapter + settings + bootstrap factory, never domain/use-case edits. Automated tests use no paid AI. Readiness verifies DB/table access, not AI availability.

# References and unresolved questions

[README](../../README.md), [architecture](../../docs/system-architecture.md), [deployment](../../docs/deployment-guide.md), [roadmap](../../docs/development-roadmap.md).

None blocking. Future decisions: structured receipt contract, end-user identity, object retention and hosting target. External runtime verification remains pending.
