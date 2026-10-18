---
title: "AI capability modules and provider contracts"
description: "Group OCR and LLM adapters by capability with independent factories and typed common outputs."
status: implemented
priority: P2
effort: 2h
branch: main
tags: [ai, architecture, ocr, llm, providers]
created: 2026-10-17
---

# Scope

Refactor existing AI infrastructure by capability. Preserve real OpenRouter behavior, shared HTTP transport and `/api/v0` contracts. OCR model metadata becomes nullable to accommodate future OCR services that do not expose an LLM model. No new provider integration or paid request is required.

# Target structure

```text
application/
  ports/ocr.py                 # OCR abstract base class
  ports/llm.py                 # LLM abstract base class
  ports/ai.py                 # AIResult metadata/validation; result subclasses in ports
infrastructure/ai/
  shared/openrouter_client.py # common transport, lifecycle, errors
  ocr/
    factory.py                # provider name -> OCR implementation
    providers/openrouter.py
  llm/
    factory.py                # provider name -> LLM implementation
    providers/openrouter.py
```

# Checklist

- [x] Inspect current adapters, ports, result types, bootstrap wiring and tests before editing; retain existing behavior and naming where practical.
- [x] Introduce shared immutable validated `AIResult` metadata contract; derive `OCRResult` and `LLMResult` in capability port modules. Permit `OCRResult.model` to be `None`; require LLM model and meaningful provider identity.
- [x] Define OCR and LLM ABCs in application ports. Every provider implements its capability method and returns the corresponding application result, with no provider payload escaping the adapter.
- [x] Move OpenRouter adapters under capability `providers` packages; keep common request transport and HTTP error handling in `shared/openrouter_client.py`, resource lifecycle in bootstrap.
- [x] Add independent factories for OCR and LLM. Reject unsupported provider names clearly. Bootstrap selects each capability independently from existing environment configuration and injects dependencies into use cases.
- [x] Explicitly map provider response content and metadata to typed common results. Use application runtime type guards to reject an adapter returning the wrong capability result with a controlled 502 error.
- [x] Preserve v0 endpoint shapes and semantics except nullable OCR model metadata; use OCRResponse/LLMResponse schemas with common AIResponse metadata. Do not add a Datalab placeholder or simulated integration.
- [x] Update tests for supported factory independence, adapter result mapping and wrong-result rejection. Retain HTTP contract tests without paid external calls. Parent verified 84 passed, 1 skipped in 6.90s; lint/format for 50 files, compile and build passed.
- [x] Update architecture/provider extension documentation: implement capability ABC, map payload into result DTO, register factory, configure provider. Document shared transport scope, nullable OCR model and runtime enforcement. README, architecture, standards, roadmap and changelog updated; no new provider implemented.
- [x] Final reviewer verification: no critical/high or blocking regression; see ../reports/ai-capability-review.md. Defensive unsupported-provider factory branch has no dedicated test.
- [ ] Real PostgreSQL/container runtime and external paid AI calls remain unverified.

# Acceptance

Each capability can gain another provider without altering the other capability or application use cases. OCR/LLM adapters expose consistent, distinct typed outputs. Existing OpenRouter flows and v0 tests pass; no new paid requests occur.

# Unresolved questions

None blocking.
