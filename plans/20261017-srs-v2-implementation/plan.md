---
title: "Triển khai FinPilot AI theo SRS v2.0"
description: "Backend P0 an toàn kế toán, FE handoff và backlog P1/P2 có truy vết."
status: in-progress
priority: P1
effort: "103–172 ngày công gồm FE; chưa gồm backlog và chờ gates"
branch: main
tags: [feature, backend, database, api, auth, frontend]
created: 2026-10-17
---

# Kế hoạch SRS v2.0

## Phạm vi
Đang thực thi từng phase theo `E:/FINTECH/finpilot-ai-backend/docs/SRS.md` ngày 17/10/2026. P01/P02 hoàn tất; trạng thái P03/P04 giữ như bảng phase; P05 implementation present, acceptance PostgreSQL/MinIO chưa đạt; P06–10 pending.
Giữ modular monolith/Clean Architecture, Python3.13/FastAPI/SQLAlchemy/PG17, OCR/LLM ports độc lập. Ledger foundation phải có trước automation.
P0 hoàn thành luồng SRS XIV qua hai mode. FE chưa có trong repo, là phụ thuộc nghiệm thu sản phẩm bắt buộc.
Ước lượng ngày công cần hiệu chỉnh sau gates, không cam kết lịch: backend 91–150, FE 12–22; không gồm backlog/chờ quyết định/provider.

## Phases
| # | Deliverable | Status | Ngày công | Chi tiết |
|---|---|---|---|---|
| 01 | Gates, contracts và nền tảng | completed | 6–10 est. | [Phase01](phase-01-contracts-foundation.md) |
| 02 | Auth, MFA và business isolation | completed | 10–16 | [Phase02](phase-02-auth-business.md) |
| 03 | Cấu hình, opening và onboarding | in-progress (foundation partial; G1/G2 and P04 gates open) | 8–13 | [Phase03](phase-03-onboarding-accounting-config.md) |
| 04 | Accounting Engine, posting và GL/TB | pending | 15–24 | [Phase04](phase-04-ledger-posting.md) |
| 05 | Chứng từ, storage và jobs/outbox | in-progress (implementation present; PostgreSQL/MinIO acceptance pending) | 10–16 | [Phase05](phase-05-documents-jobs.md) · [Progress](../reports/phase-05-progress-2026-10-18.md) |
| 06 | Structured extraction và AI suggestions | pending | 10–17 | [Phase06](phase-06-extraction-suggestions.md) |
| 07 | Policy, review, auto và mode switching | pending | 12–20 | [Phase07](phase-07-automation-review.md) |
| 08 | Reports, dashboard và notifications | pending | 12–20 | [Phase08](phase-08-reporting-dashboard.md) |
| 09 | Frontend handoff và tích hợp API thật | pending | 12–22 | [Phase09](phase-09-frontend-handoff.md) |
| 10 | Kiểm định, vận hành và nghiệm thu | pending | 8–14 | [Phase10](phase-10-release-operations.md) |

## Dependencies và invariants
01→02→03.foundation→04→03.finalize; 04→05→06→07→08→10. FE09 bắt đầu contract từ01, nghiệm thu sau08. P03 parent hoàn tất sau finalize; P04 không đợi parent P03. Mode consent có thể pending capability; auto chỉ enable sau07.
Business authorization xuyên mọi module; AI không ghi ledger; posting atomic với audit/outbox; shared locks cho mode/pause/close; opening/posted/confirmed reports bất biến.
V0 legacy cách ly; không tùy tiện gán owner hoặc suy journal từ income/expense.

## Gates và tài liệu
- User xác nhận 17/10/2026 regime và bộ mẫu báo cáo đầu tiên **chưa chốt**; chặn rules/templates, foundation/auth có thể tiếp tục.
- [G1–G7 và rủi ro](decisions-and-risks.md): regime/report, rounding/FX, provider/session/storage/worker, thresholds, retention/RPO/RTO, FE repo/owner, tải thiết kế.
- [Mọi mã SRS/FE/AC](requirements-traceability.md); [codebase gaps](reports/codebase-gap-analysis.md).
- [Backlog P1/P2 có acceptance](backlog-p1-p2.md); [persistent tasks](tasks.json), chưa hydrated vì không có TaskCreate.
- [Accounting research](reports/research-accounting.md); [platform research](reports/research-platform.md).

## DoD
API+migration+validation+auth+tests+audit/error handling; accountant-approved dataset; AC001–029; FE API thật loading/empty/error/stale/job states; security/load/restore evidence.
Backend done chưa đủ product MVP done. Không claim all SRS complete nếu backlog P1/P2 chưa triển khai.

## Handoff
Tiếp tục implementation theo pha kế tiếp bằng:
`/cook E:/FINTECH/finpilot-ai-backend/plans/20261017-srs-v2-implementation/plan.md`
Không có set-active-plan.cjs nên không kích hoạt bằng script; không có development-rules.md nên dùng docs/code-standards.md. P01/P02 completed; các phase còn lại theo trạng thái ở bảng, không suy implementation present thành accepted/completed.

## Review
[Audit 13 findings](reports/plan-audit.md) được tích hợp trong phase amendments; [validation](reports/plan-validation.md) ghi kiểm tra cấu trúc và gate user xác nhận. Không coi review plan là implementation verification.

## Progress
Phase01 and P02 are complete. P03 has accounting configuration/opening draft foundations; G1/G2 await accountant approval, and opening posting awaits P04. P02 validation: 139 passed, 0 failed, 0 skipped on PostgreSQL 17.11; see [P02 progress](reports/phase-02-progress.md). P03 remains in progress while business gates and P04 posting are open.

P05 local validation: 146 passed/16 skipped (focused 7 passed/3 skipped), lint/format/compile/migration smoke đạt; chưa chạy thực PostgreSQL/MinIO cho P05, chưa có CI run evidence. [P05 report](../reports/phase-05-progress-2026-10-18.md) giữ acceptance pending; P03/P04 status không đổi.
