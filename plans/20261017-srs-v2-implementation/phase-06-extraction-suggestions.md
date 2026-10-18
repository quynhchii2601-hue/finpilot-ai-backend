# Phase 06 — Structured extraction và AI suggestions

## Context / Overview
[Plan](plan.md) · [Traceability](requirements-traceability.md) · [Gap](reports/codebase-gap-analysis.md) · [Gates/Risks](decisions-and-risks.md). P0; status pending; effort 10–17 ngày công, khoảng ước lượng cần hiệu chỉnh; dependencies: P03, P04, P05.

## Key insights / Requirements
EXT-001…013; AIA-001…014; AC-014,015.

## Architecture
XML structured parse trước OCR/Vision. Giữ OCRService/LLMService độc lập; OCR text untrusted. Structured schema/use case mới, không biến raw OCR endpoint thành ledger writer. Prompt/model/config/rule/source versions và execution metadata có provenance.

## Affected files (dự kiến khi implementation)
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/extraction.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/accounting_suggestions.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/application/ports/document_extraction.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/infrastructure/ai/xml_parser.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/src/finpilot_ai_backend/presentation/api/v1/accounting_suggestions.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/tests/integration/test_accounting_suggestions.py` — deliverable module trong steps.
- **create** `E:/FINTECH/finpilot-ai-backend/migrations/versions/<next_revision_phase_06>.py` — revision mới, tên/thứ tự chốt lúc thực hiện, không sửa migration đã dùng.
- **delete**: không dự kiến.

## Implementation steps / Todo
1. [ ] Define extraction DTO fields §13 + line items/tax/currency; missing=null+warning, no hallucination; arithmetic consistency deterministic; unreliable fields flagged.
2. [ ] XML parse/validate; PDF/image OCR page caps/provider capabilities G3. Nếu contract binary OCR cũ không đủ, thêm document extraction port thay vì phá v0/ghép OCR vào LLM.
3. [ ] Version prompt/model/execution/usage; minimal/redacted provider payload; strict JSON schema + business checks, malformed output fail-safe. Provider errors translated, không raw vendor response.
4. [ ] Load config/chart/source version, generate multi-line draft/explanation/warnings, validate active account/business/balance/source; AI adapter không có ledger write port.
5. [ ] Draft edit expected_version creates revision, invalidate approvals/decisions; source revision binding, submit phase07. Dedupe source+prompt/config/rule version nhưng posting vẫn unique semantic identity. Usage actual/unknown + operational spend caps.

## Tests / Success criteria
XML/PDF/PNG/JPG synthetic accountant-reviewed fixtures; missing/tampered/foreign/imbalanced, schema hallucination/prompt injection/stale config/source, retry dedupe. Mock transport no paid calls CI; injection cannot bypass rules/tool permissions. Model/token metadata unknown không bịa; live smoke chỉ với budget rõ sau G3.

## Risk / Security / Next steps
Mọi resource/user action và worker payload phải business-scoped; nested FK cùng business; secrets/redacted errors/logs; không dữ liệu tài chính thật trong fixture. Mỗi requirement chuyển thành test và gắn evidence trong traceability trước đánh dấu done.
Chốt gates áp dụng; review contract/migration và critical invariants trước thực hiện. Unit/domain qua fake ports; PG integration cho persistence/constraints/concurrency. Tuân thủ `E:/FINTECH/finpilot-ai-backend/docs/code-standards.md`; development-rules.md không tồn tại. Next theo dependency graph tasks.json; FE dependency và release gate không bị bỏ qua.
