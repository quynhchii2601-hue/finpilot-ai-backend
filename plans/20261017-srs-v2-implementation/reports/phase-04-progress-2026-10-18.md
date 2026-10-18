# P04 progress report — 2026-10-18

## Status

P04 is **in progress and not accepted yet**. Core journal, posting, ledger, fiscal-period, and opening-balance API foundations are implemented. G1/G2 remain blocked pending confirmation by the responsible accountant; the service rejects posting until approved configuration and catalogs are present. No regime, chart, report template, or rounding rule was seeded or selected by this implementation.

## Delivered in this increment

- Added migration `0009_accounting_engine` and SQLAlchemy models for catalog accounts, journal entries and lines, posting records, and transactional accounting outbox events. Composite foreign keys bind journals, periods, configurations, charts, lines, accounts, posting receipts, and opening batches to the same tenant/configuration scope.
- Added journal draft create/read/update with optimistic version checks, line-level debit/credit validation, chart/account and fiscal date checks, submit for review, Chief Accountant approval, and manual posting.
- Added atomic posting service with business → period → journal row locks; PostgreSQL `NUMERIC(20,4)`/Python `Decimal`; currency precision guard; canonical idempotency digest; semantic-source duplicate protection; audit and outbox writes in the same transaction. AUTO posting has an internal policy authorization interface and no public auto-post endpoint.
- Added PostgreSQL/SQLite persistence guards against changing posted journals/lines, posting receipts, and finalized opening batches/lines. PostgreSQL also checks balanced journal totals at transaction commit.
- Hardened transaction coordination: journal create/update/submit/approve/post, period transitions, opening confirmation, and reversal recheck membership after tenant lock; operations acquire business then period before journal/source locks. Period close also blocks outstanding opening batches.
- Added database posting-transition guards, PostgreSQL commit-time same-currency/balance/receipt/audit/outbox invariants, and SQLite balance/currency/receipt/audit/outbox guards. The DB application role still requires deployment-time privilege review so it cannot disable triggers.
- Tightened reversal idempotency so a reused key with a changed date, period, or reason returns 409. Draft money API fields reject floating-point input before Decimal conversion.
- Added General Ledger and Trial Balance reads from posted journals, fiscal-period list/lock/reopen APIs, append-only full-reversal entry API, and P03 opening confirmation/posting endpoint. Opening zero-balance confirmation stores a receipt without creating monetary lines. Opening posting checks approved G1/G2, chart accounts, balance, period, revision and idempotency before atomically finalizing the batch.
- Added API authorization coverage for staff draft creation, staff approval denial, Owner write denial, Chief approval, G1/G2 posting block, and cross-business resource-ID access denial.

## Verification evidence

- PostgreSQL image/version: PostgreSQL **17.11** via Docker container `finpilot-p04-pg`; a fresh database was migrated to `0009_accounting_engine` successfully after final trigger changes.
- Full test suite with `TEST_POSTGRES_URL` set to that fresh database: **154 passed, 0 failed, 0 skipped**.
- P04 PostgreSQL accounting tests: **5 passed**, including concurrent duplicate posting, direct draft-to-posted transition rejection, locked-period rejection, reversal immutability, and nonzero/zero opening confirmation with idempotent retry. P02 PostgreSQL concurrency suite: **8 passed**.
- Ruff: `uv run ruff check src tests migrations` passed. `uv build` built both source distribution and wheel successfully. `create_app().openapi()` generated **49 paths**.

## Remaining acceptance work / blockers

1. G1/G2 workflow is intentionally pending: no accountant-approved regime, chart/report catalogs, precision/rounding decision, fiscal-year configuration, or golden dataset. Therefore a real business cannot post yet. Add the authorized approval workflow only after the accountable role/process is defined.
2. Extend PostgreSQL acceptance coverage for concurrent opening confirmation, stale revision, invalid account, approval-gate rejection, concurrent reversal, period-close-vs-create/post races, changed-payload idempotency, and transaction rollback/audit/outbox failure.
3. Add exhaustive API-level RBAC/tenant tests for every accounting route; current API tests cover representative role and cross-business cases. Period lock/reopen uses Chief `MANAGE_LEDGER`; final business approval policy still needs its owner.
4. Add cursor pagination/date-range filters to GL/TB and broader lifecycle/reversal response contract coverage.
5. Verify migration guards with the production runtime DB role (not a superuser), ensure that role cannot disable triggers, and document deployment/rollback procedure. The local migration/tests currently use the Docker test database owner.

P04 must remain in progress until these tests and business approvals are complete. P03/P02 compatibility has been preserved aside from the new migration and the P02 PostgreSQL fixture's expected schema-head assertion.
