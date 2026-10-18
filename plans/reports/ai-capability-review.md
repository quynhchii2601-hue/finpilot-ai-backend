# AI capability refactor review

## Scope and result

Read-only review of capability ports/results, AI use cases, independent factories, OpenRouter adapters/shared client, bootstrap wiring, API v0 schemas/routes and related tests. No production edits.

No critical/high findings or blocking regression identified.

## Contract and behavior checks

- OCR/LLM abstract base classes require the appropriate asynchronous method. Each adapter derives from its capability ABC.
- Immutable `OCRResult`/`LLMResult` share validated metadata. OCR permits absent model/token metadata; LLM requires a nonempty model. Invalid token types, negative counts and meaningless provider/model values rejected at construction.
- OpenRouter transport returns an infrastructure-only completion. Each adapter explicitly maps it to the correct application DTO, keeping vendor payloads outside application code.
- Application runtime guards reject raw dictionaries, shared base results and opposite-capability results using sanitized `AIProviderError` responses. Tests cover both endpoints and all three invalid result categories.
- API v0 retains endpoint paths and common output fields. OpenAPI correctly separates nullable OCR model metadata from the required LLM model string.
- OCR/LLM factories independent and bootstrap delegates selection. Adding a new provider can remain inside the relevant capability, configuration and composition wiring; application use cases need no vendor dependency.
- Existing HTTP payloads, image encoding, independent model configuration, concurrency/deadline cleanup, error sanitation and incomplete-response rejection preserved.

## Validation

Parent/tester supplied **84 passed, 1 skipped**, no warnings. This review inspected tests and did not repeat them. Tests meaningfully cover DTO validation/immutability, ABC enforcement, mapped adapter output, nullable OCR serialization, distinct response schemas, factory model selection and runtime result rejection.

Minor coverage gap: unsupported provider selection is rejected by Settings literals, with defensive ValueErrors in both factories, but no explicit rejection test exists. No defect observed; optional follow-up can test configuration rejection without bypassing Pydantic validation.

PostgreSQL runtime and paid OpenRouter behavior remain outside local verification. No new provider integration claimed; Datalab remains an extension example only.

## Unresolved questions

None blocking the refactor.
