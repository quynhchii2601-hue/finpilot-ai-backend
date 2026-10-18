# Khảo sát Accounting và Reporting

Ngày: 2026-10-17. Phương pháp: đọc SRS, source và tests; không chạy tests trong lượt lập kế hoạch.

## Bằng chứng hiện trạng

- `src/finpilot_ai_backend/domain/transactions.py`: chỉ income/expense, chưa có journal, account, period, business scope.
- `src/finpilot_ai_backend/infrastructure/database/models.py`: chỉ TransactionModel; có Decimal/Numeric(20,4), chưa có journal/account/period.
- `src/finpilot_ai_backend/infrastructure/database/unit_of_work.py`: nền commit/rollback dùng lại được.
- `src/finpilot_ai_backend/application/ports/persistence.py`: repository hiện chưa tenant scope.
- `tests/test_migrations.py`: PostgreSQL roundtrip tiền/timezone có điều kiện; chưa kiểm chứng locking/races kế toán. CI đã cấu hình PostgreSQL service.

## Thiết kế đề xuất

1. Accounting Engine là đường posting duy nhất; AI không nắm repository ghi ledger. Ledger MVP đọc journal lines đã ghi sổ thay vì tạo thêm nguồn số dư phải đồng bộ.
2. Opening balances là draft batch có import provenance, xác nhận rõ kể cả bằng 0; chuyển thành opening journal cân đối. Không cộng lại bảng opening_balances khi tính số dư.
3. Posting trong một transaction: khóa automation/config gate, fiscal period, source/suggestion/review/journal theo thứ tự thống nhất; kiểm tra lại mode, policy, period, onboarding, revision, account và cân đối; ghi receipt, decision, audit, outbox cùng commit.
4. Idempotency key theo business/operation kèm request hash; cùng key khác payload trả conflict. Thêm semantic posting identity chống post trùng khi đổi key, không unique document tuyệt đối vì một chứng từ có thể sinh nhiều nghiệp vụ hợp lệ.
5. Mode/pause và post chia sẻ gate lock; close và post chia sẻ period lock. Approval gắn source/suggestion revision. Không tự duyệt backlog khi bật Full Auto.
6. Reversal tạo journal mới tại kỳ mở; giữ nguyên nội dung original. Ledger tính cả original lẫn reversal, không loại original chỉ vì lifecycle hiển thị REVERSED.
7. Report deterministic, snapshot đọc nhất quán, template/config version, lineage tới journal line và source version. Confirmation/export gắn snapshot bất biến.

## Kiểm thử cần có

- PostgreSQL thật: post đồng thời; retry sau commit trước HTTP response; crash rollback; post-vs-close/mode/pause; approve-vs-edit; reversal race.
- AC-026 kiểm tra API và DB mutation guards; AC-027 golden dataset gồm opening, posted, reversal, draft, rejected; AC-029 drill-down từ snapshot.
- Không suy diễn journal hoặc business owner cho transaction demo cũ.

## Điểm cần chốt

User xác nhận ngày 2026-10-17: **chưa chốt chế độ kế toán và mẫu báo cáo đầu tiên; đây là điều kiện trước triển khai quy tắc và mẫu**. Cần thêm quy tắc làm tròn, currency và close blockers. Chưa hỗ trợ FX thì từ chối foreign-currency posting thay vì ngầm quy đổi.
