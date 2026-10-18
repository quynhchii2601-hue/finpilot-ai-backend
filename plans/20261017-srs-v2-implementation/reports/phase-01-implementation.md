# Phase01 implementation và sync-back

Ngày: 17/10/2026. Scope: foundation Phase01; các business modules P02–10 chưa hoàn tất. Report tổng hợp evidence do root cung cấp; project-manager chỉ cập nhật tài liệu/trạng thái, không chạy lại tests hoặc sửa application code trong lượt sync-back này.

## Kết quả và giới hạn scope
- Contract baseline có inventory 76 API mục tiêu §35 và supplementary APIs, business scope, Decimal/timezone/version/idempotency/error/job conventions; không expose endpoint giả như implementation thật.
- Foundation v1 health và production isolation của business/AI v0 được triển khai; legacy demo rows giữ unassigned, không chuyển thành business/account/journal.
- G1–G7 có ownership/điều kiện đóng/phase áp dụng; supported-catalog và accountant-approved golden dataset workflow được ghi. Chưa đóng gates hay tạo bộ dữ liệu kế toán chuẩn hoàn chỉnh.
- Client generation **deferred P09/G6**, chỉ sinh từ OpenAPI thực sau khi có FE repository/origin và P0 contracts ổn định. P01 không claim đã generate client.
- Append-only audit/security persistence thuộc P02; transactional outbox persistence/atomic engine publishing thuộc P04; dispatcher/consumers P05. P01 chỉ port/contracts nền tương ứng, không claim ledger/jobs đã hoạt động.

## Validation evidence
Theo kết quả kiểm tra root chuyển cho project-manager:

| Kiểm tra | Kết quả |
|---|---|
| Tests | **89 passed, 1 skipped** |
| Ruff lint/format | Passed |
| Code review ban đầu | 8/10; findings cần xử lý |
| Sau xử lý findings | Resolved; recheck **0 critical** |

Không suy điểm review mới từ kết quả 0 critical. Một test skipped vẫn là giới hạn kiểm định, không coi 89 passed là bằng chứng toàn bộ SRS hoặc PG concurrency đã đạt. Chưa chạy live AI/provider, load/restore hoặc frontend acceptance trong scope này.

## Sync-back trạng thái
- `plan.md`: in-progress; Phase01 completed; Phase02–10 pending.
- `phase-01-contracts-foundation.md`: 4/4 steps checked; current status completed; effort 6–10 ngày công giữ là estimate ban đầu, chưa có actual effort.
- `tasks.json`: P01 và P01.1–P01.4 completed; 71 task records khác pending; persistent tasks chưa hydrate session vì không có TaskCreate.
- Full-plan sweep không phát hiện completed task không map được phase; phase khác không tự đánh dấu done. Dependency DAG 76 nodes giữ nguyên, không vòng.

## Final dependencies
P02.1 chờ P01 (đã complete); P02 các bước sau vẫn theo predecessor và aggregate cuối phase. P03.foundation→P04→P03.finalize không vòng; auto enable sau P07, onboarding consent không đợi policy runtime. FE client/E2E vẫn gate P09/G6. G1 regime/report templates chưa chốt: không chặn auth foundation, vẫn chặn accounting rules/templates.
