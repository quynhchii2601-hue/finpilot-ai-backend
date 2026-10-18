# Rà soát kế hoạch

Ngày: 2026-10-17. Hai reviewer độc lập, bốn góc nhìn: failure modes, assumptions, security và scope. Đây là review tài liệu, không phải kết quả kiểm thử mã nguồn.

Các phát hiện trùng được gộp; root chấp nhận các chỉnh sửa sau trong phạm vi lập kế hoạch đã được yêu cầu. Kiểm chứng bản cuối được ghi trong `plan-validation.md`.

| # | Mức độ | Vị trí draft | Phát hiện và chỉnh sửa được chấp nhận |
| --- | --- | --- | --- |
| 1 | High | P03/P04/P07, tasks | Tách foundation cấu hình khỏi finalization opening/onboarding; Engine chờ foundation, không chờ toàn P03. Auto readiness nghiệm thu sau P07. |
| 2 | High | P03/P04 | OPENING_CONFIRM cho phép trước onboarding complete khi owner/config/batch hợp lệ; ordinary posting vẫn chặn. |
| 3 | High | P04/P08 | Phân kỳ theo accounting/effective_date; posted_at chỉ audit/cutoff. Opening không thành turnover; reversal kỳ sau vẫn đúng. |
| 4 | High | P05 | Gắn scan/extraction/download với object version+checksum bất biến, chặn overwrite accepted files và kiểm thử race. |
| 5 | High | P02/P04/P05 | Audit/outbox schema+writer phải sẵn trước người dùng đầu tiên/posting; P05 phụ trách dispatcher/consumer. |
| 6 | Medium | P04 | Lifecycle REVERSED suy từ append-only reversal link/event, không sửa original posted header. |
| 7 | Medium | P04 | Semantic identity phải do server xác định; client không đổi allocation để né dedup. |
| 8 | Medium | P03/P04 | Số dư bằng 0 dùng immutable confirmation receipt, không tạo journal zero lines giả. |
| 9 | Medium | P08 | Lineage cộng contributions tại additive nodes; formula/sign/rounding tái dựng bằng calculation graph. |
| 10 | Medium | P02 | Cookie Secure/HttpOnly/host-only/SameSite; Origin/CSRF cho login/refresh/logout/mutations; negative cross-origin tests. |
| 11 | Medium | P05 | Fencing token/current claim ngăn worker mất lease ghi đè kết quả mới; test stale completion. |
| 12 | Medium | tasks.json | Dependency các bước phải theo prerequisite thực, parent là aggregate; không cho bước dùng schema/engine trước khi tạo. |
| 13 | Low | P05 | Đường dẫn Compose đúng là compose.yaml, không phải docker-compose.yml. |

Không có phát hiện nào bị bác bỏ. Tổng hợp: 5 High, 7 Medium, 1 Low; không có Critical sau khi gộp. Các quyết định nghiệp vụ chưa được chốt vẫn là gates, không được xem review này là phê duyệt quy tắc kế toán hay mẫu báo cáo.
