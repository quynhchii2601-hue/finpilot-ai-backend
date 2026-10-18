# Requirements traceability — SRS v2.0

262 mã unique trích từ SRS, mỗi mã một dòng; trạng thái từng mã ở cột Scope/status không đồng nghĩa phase đã được nghiệm thu. Cột yêu cầu giữ nguyên nội dung SRS; acceptance là assertion hành vi tương ứng, không chỉ test tên module. P0 cần negative/isolation/version/retry test liên quan; FE thật là release dependency. P1/P2 không bị bỏ, có backlog acceptance.

| ID | Yêu cầu / assertion phải đạt | Owner phase | Scope/status | Validation |
|---|---|---|---|---|
| AUTH-001 | Đăng ký bằng email và mật khẩu. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-002 | Đăng nhập và cấp session. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-003 | Xác minh email. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-004 | Khôi phục mật khẩu. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-005 | Đăng xuất và thu hồi session. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-006 | Kiểm soát quyền truy cập dữ liệu doanh nghiệp. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-007 | Rate limit đăng nhập. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-008 | Quản lý session expiration. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-009 | Ghi log sự kiện bảo mật. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-010 | Hỗ trợ MFA cho tài khoản có khả năng thực hiện nghiệp vụ tự động quan trọng. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| AUTH-011 | Business Owner mời, xem, đổi vai trò và thu hồi tài khoản thành viên của business mình. | P02 | P0; pending | API integration; business/role authorization, invite replay, revoke/session behavior |
| BUS-001 | Tạo Business Profile. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-002 | Kiểm tra trường bắt buộc. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-003 | Lưu thông tin doanh nghiệp. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-004 | Liên kết doanh nghiệp với tài khoản người dùng. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-005 | Cho phép chỉnh sửa các trường được phép. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-006 | Ngăn truy cập chéo dữ liệu doanh nghiệp. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-007 | Quản lý trạng thái onboarding. | P02 | P0; pending | Assert đúng hành vi yêu cầu; API/integration + ownership/security negative |
| BUS-008 | Một business hỗ trợ nhiều tài khoản thành viên; mỗi tài khoản có membership và một role riêng trong business. | P02 | P0; pending | Multi-member business integration; membership uniqueness and tenant isolation |
| BUS-009 | Enforce quyền theo Business Owner, Chief Accountant và Accounting Staff cho mọi API, job và tài nguyên thuộc business. | P02 | P0; pending | Role permission matrix; deny-by-default API/job/resource tests |
| CONFIG-001 | Lưu accounting configuration. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-002 | Khởi tạo hệ thống tài khoản phù hợp với chế độ được chọn. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-003 | Quản lý fiscal year và fiscal periods. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-004 | Kiểm tra cấu hình hợp lệ. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-005 | Lưu phiên bản và ngày hiệu lực của cấu hình. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-006 | Không tự động thay đổi cấu hình ảnh hưởng dữ liệu đã ghi sổ. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-007 | Hỗ trợ thêm tài khoản chi tiết hợp lệ. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| CONFIG-008 | Chỉ cung cấp các chế độ và mẫu báo cáo đã được triển khai, kiểm thử. | P03 | P0; pending | Assert đúng hành vi yêu cầu; Config/opening domain + PG integration |
| AUTO-FE-001 | Hiển thị hai lựa chọn dưới dạng radio cards. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-002 | Giải thích ngắn gọn sự khác biệt giữa hai chế độ. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-003 | Hiển thị luồng xử lý tương ứng. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-004 | Mặc định lựa chọn Human-in-the-loop. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-005 | Chỉ cho phép tiếp tục sau khi người dùng xác nhận. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-006 | Khi chọn Full Automation, hiển thị cảnh báo và chính sách tự động ghi sổ. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-007 | Có checkbox xác nhận đã hiểu cơ chế tự động ghi sổ. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-008 | Hiển thị kết quả cấu hình tại màn hình xác nhận cuối. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-009 | Cho phép đổi chế độ sau này qua Settings. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-FE-010 | Không mô tả Full Automation như cam kết không bao giờ cần kế toán kiểm tra. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AUTO-001 | Lưu automation_mode cho doanh nghiệp. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-002 | Hỗ trợ hai giá trị FULL_AUTO và HUMAN_IN_THE_LOOP. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-003 | Mặc định HUMAN_IN_THE_LOOP. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-004 | Hỗ trợ API xem/chỉnh sửa automation configuration. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-005 | Lưu lịch sử thay đổi chế độ. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-006 | Lưu user ID, timestamp và phiên bản policy. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-007 | Không thay đổi các bút toán đã posted khi đổi mode. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-008 | Dừng auto-posting khi chế độ được chuyển về HUMAN_IN_THE_LOOP. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-009 | Yêu cầu kiểm tra lại mode và policy ngay trước khi ghi sổ. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-010 | Bảo đảm cấu hình phù hợp với trạng thái onboarding. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-011 | Giới hạn quyền đổi chế độ cho chủ tài khoản hợp lệ. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-012 | Nếu auto-posting bị tắt trong lúc job đang chạy, job phải kiểm tra lại trước khi commit. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-001 | Hiển thị chế độ hiện tại. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-002 | Cho phép chuyển FULL_AUTO sang HUMAN_IN_THE_LOOP. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-003 | Cho phép chuyển HUMAN_IN_THE_LOOP sang FULL_AUTO sau xác nhận. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-004 | Lưu audit log khi đổi mode. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-005 | Chế độ mới áp dụng cho bước quyết định ghi sổ kể từ khi thay đổi có hiệu lực. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-006 | Các đề xuất đang xử lý được kiểm tra lại theo chính sách hiện hành trước khi ghi sổ. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-007 | Không tự động phê duyệt hàng loạt các đề xuất cũ khi người dùng bật Full Automation. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-008 | Không đảo các bút toán đã ghi sổ khi người dùng tắt Full Automation. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| AUTO-SW-009 | Cho phép tạm dừng auto-posting khi phát hiện lỗi nghiêm trọng. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| DASH-001 | Tổng hợp số liệu từ dữ liệu kế toán đã posted. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-002 | Trả về KPI theo kỳ. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-003 | Trả về dữ liệu biểu đồ. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-004 | Thống kê AI jobs. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-005 | Thống kê auto-posted và manually approved entries. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-006 | Lọc dữ liệu theo business. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-007 | Cache dữ liệu thống kê phù hợp. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DASH-008 | Phân biệt dữ liệu chính thức và dữ liệu dự kiến. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden posted totals + business/cache isolation |
| DOC-001 | Upload tài liệu. | P05 | P0; implementation present; PostgreSQL/MinIO acceptance pending | Unit/API pass; MinIO signed upload test configured in CI but not executed locally |
| DOC-002 | Validate file type và file size. | P05 | P0; implementation present; P05 external acceptance pending | PDF/XML/JPG/JPEG/PNG signature, size, filename, XML XXE, image decode tests |
| DOC-003 | Lưu file gốc trong Object Storage. | P05 | P0; implementation present; MinIO acceptance pending | S3 adapter/integration test configured; actual MinIO endpoint unavailable locally |
| DOC-004 | Tạo document record. | P05 | P0; implemented; PostgreSQL acceptance pending | API/migration SQLite tests pass; PostgreSQL migration and integration execution pending |
| DOC-005 | Kiểm tra checksum. | P05 | P0; implementation present; storage/PG acceptance pending | SHA-256 verified before and after promotion; per-business unique constraint and duplicate test |
| DOC-006 | Kiểm tra dấu hiệu trùng theo thông tin nghiệp vụ. | P05 | P0; foundation for P06 | Versioned HMAC invoice key helper; P05 cannot compare invoice fields before P06 extraction |
| DOC-007 | Tạo AI extraction job. | P05 | P0; P06-ready preparation job only | Upload atomically creates DOCUMENT_PREPARATION job; AI extraction remains P06 and is not claimed complete |
| DOC-008 | Lưu extracted data. | P05/P06 integration | P0; pending | Extracted-data persistence chưa triển khai; preparation jobs không đáp ứng requirement này |
| DOC-009 | Lưu lịch sử chỉnh sửa. | P05/P06 integration | P0; pending | Extracted-data edit history chưa triển khai; immutable file version không thay thế lịch sử chỉnh sửa nghiệp vụ |
| DOC-010 | Cung cấp signed URL có thời hạn. | P05 | P0; implementation present; MinIO acceptance pending | Signed download/preview TTL implemented; actual adapter integration execution pending; see [P05 report](../reports/phase-05-progress-2026-10-18.md) |
| DOC-011 | Quản lý trạng thái chứng từ. | P05 | P0; preparation lifecycle present; extraction lifecycle pending P06 | Upload/preparation job states tested locally; no claim AI extraction/verified lifecycle complete |
| DOC-012 | Hỗ trợ retry job. | P05 | P0; preparation retry implemented; PostgreSQL acceptance pending | Local retry API/worker tests pass; PostgreSQL SKIP LOCKED/reclaim/stale-worker fencing integration test is configured but was not executed locally |
| DOC-013 | Kiểm tra file độc hại. | P05 | P0; fail-closed adapter present; service acceptance pending | Unit/API scanner clean/infected/unavailable cases; real ClamAV deployment smoke not evidenced by test adapter |
| DOC-014 | Phân tách chứng từ gốc và dữ liệu được xác nhận. | P05/P06 integration | P0; pending | Original file version có foundation; extracted/confirmed-data workflow còn pending P06 |
| EXT-001 | Nhận job. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-002 | Ưu tiên đọc cấu trúc XML nếu tài liệu là hóa đơn XML hợp lệ. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-003 | Sử dụng OCR/Vision khi cần. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-004 | Trả về structured JSON. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-005 | Validate JSON schema. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-006 | Chuẩn hóa dữ liệu. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-007 | Phát hiện missing fields. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-008 | Kiểm tra tính nhất quán số liệu. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-009 | Lưu model version. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-010 | Lưu execution metadata. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-011 | Hỗ trợ retry. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-012 | Không tự bịa thông tin còn thiếu. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| EXT-013 | Cảnh báo trường dữ liệu không đáng tin cậy. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-001 | Nhận dữ liệu chứng từ/giao dịch. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-002 | Tải accounting configuration. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-003 | Tải chart of accounts. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-004 | Tạo đề xuất hạch toán. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-005 | Validate account codes. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-006 | Validate Debit/Credit. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-007 | Kiểm tra tính hợp lệ của dữ liệu nguồn. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-008 | Lưu AI explanation. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-009 | Lưu model/prompt version. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-010 | Không tự post journal entry. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-011 | Gửi đề xuất đến Workflow/Policy Engine. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-012 | Cho phép cập nhật bản nháp. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-013 | Tránh tạo đề xuất gây ghi sổ trùng. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| AIA-014 | Lưu version của source data. | P06 | P0; pending | Assert đúng hành vi yêu cầu; Synthetic fixtures/schema/provider mock + stale source |
| REV-001 | Tạo review request. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-002 | Lưu lý do yêu cầu review. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-003 | Cho phép chỉnh sửa bản nháp. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-004 | Xác nhận phê duyệt. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-005 | Validate lại trước khi ghi sổ. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-006 | Hỗ trợ từ chối. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-007 | Ghi audit log. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-008 | Chống approve trùng. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-009 | Phát hiện dữ liệu thay đổi trong khi review. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| REV-010 | Chỉ chủ tài khoản hợp lệ được phê duyệt. | P07 (settings nền P03) | P0; pending | Assert đúng hành vi yêu cầu; Workflow integration + PG race + audit |
| ACC-001 | Quản lý Chart of Accounts. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-002 | Tạo journal entry draft. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-003 | Validate journal entry lines. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-004 | Bắt buộc tổng Debit = Credit theo cơ sở hạch toán. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-005 | Kiểm tra tài khoản đang hoạt động. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-006 | Kiểm tra fiscal period. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-007 | Kiểm tra chứng từ nguồn và nguy cơ duplicate. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-008 | Ghi sổ qua database transaction nguyên tử. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-009 | Hỗ trợ auto-posting. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-010 | Hỗ trợ posting sau user approval. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-011 | Lưu posting actor. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-012 | Lưu automation policy version nếu auto-posted. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-013 | Không sửa trực tiếp posted entries. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-014 | Hỗ trợ reversal/correction. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-015 | Tính General Ledger. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-016 | Tính Trial Balance. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-017 | Quản lý period close. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-018 | Chặn posting vào kỳ khóa. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-019 | Idempotent posting. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-020 | Truy vết đến chứng từ và dữ liệu nguồn. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-021 | Kiểm soát đồng thời khi nhiều job yêu cầu post. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-022 | Sử dụng Decimal/Numeric chính xác. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-023 | Hỗ trợ kiểm tra nhất quán ledger và các bảng tổng hợp. | P04 | P0; pending | Assert đúng hành vi yêu cầu; Domain invariants + PG constraints/concurrency |
| ACC-024 | Quản lý bút toán liên quan đến nhiều loại tiền tệ khi tính năng đó được triển khai. | B08 | P2 gated; pending | Assert đúng hành vi yêu cầu; FX golden + PG consistency |
| TXN-001 | Tạo/import transaction. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-002 | Chuẩn hóa transaction data. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-003 | Phát hiện duplicate. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-004 | Liên kết transaction với document. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-005 | Phân loại giao dịch. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-006 | Đồng bộ trạng thái xử lý. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-007 | Truy xuất bút toán liên quan. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| TXN-008 | Hỗ trợ import bất đồng bộ. | B01 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Import normalization/dedup/async + source links |
| REC-001 | Nhận dữ liệu ngân hàng. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-002 | Chuẩn hóa thông tin. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-003 | Đề xuất match theo số tiền, ngày và nội dung. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-004 | Hỗ trợ matching 1-1. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-005 | Hỗ trợ matching nhiều giao dịch trong phiên bản mở rộng. | B09 | P2 deferred; pending | Assert đúng hành vi yêu cầu; Allocation sums/unique/concurrent match |
| REC-006 | Ngăn đối soát trùng. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-007 | Lưu trạng thái matching. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-008 | Cung cấp exception list. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-009 | Audit reconciliation. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| REC-010 | Không tự xác nhận match có rủi ro chỉ dựa trên AI similarity. | B02 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Deterministic match + double-confirm race + audit |
| RPT-001 | Đọc dữ liệu từ Accounting Engine. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-002 | Tổng hợp theo fiscal period. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-003 | Mapping account balances sang report lines. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-004 | Validate dữ liệu báo cáo. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-005 | Tính các chỉ tiêu bằng deterministic rules. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-006 | Lưu report snapshot. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-007 | Export PDF. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-008 | Export Excel. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-009 | Lưu report generation history. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-010 | Hỗ trợ truy vết các chỉ tiêu. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-011 | Cảnh báo thiếu dữ liệu. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-012 | Hỗ trợ manual review và confirmation. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-013 | Không dùng LLM tự tính toán chỉ tiêu chính thức. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-014 | Hỗ trợ report templates có version. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| RPT-015 | Phân biệt report draft và report đã được xác nhận. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| COP-001 | Quản lý chat conversations. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-002 | Lưu message history. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-003 | Streaming AI response. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-004 | Authorized tool calling. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-005 | Query structured accounting data. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-006 | Retrieve document references. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-007 | Truy xuất report lineage. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-008 | Hạn chế quyền dữ liệu theo business. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-009 | Chống prompt injection. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-010 | Log AI usage. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-011 | Trả về source references. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-012 | Không thực hiện mutation kế toán từ chat trong MVP. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| COP-013 | Nêu rõ kỳ dữ liệu dùng trong câu trả lời. | B04 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Read-only authorized tools/injection/isolation/source+period |
| INT-001 | Quản lý connector. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-002 | Secure credentials. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-003 | OAuth/cơ chế cấp quyền tương ứng nếu có. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-004 | Manual sync. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-005 | Scheduled sync. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-006 | Sync cursor. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-007 | Retry. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-008 | Idempotent import. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-009 | Webhook support. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-010 | Lưu external ID. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-011 | Normalization. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-012 | Audit connection activities. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| INT-013 | Kiểm soát quyền truy cập và phạm vi đồng bộ. | B03 | P1 deferred; pending | Assert đúng hành vi yêu cầu; Per-connector sandbox/signature/replay/cursor/idempotency |
| NOTI-001 | Tạo notification. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| NOTI-002 | Read/unread. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| NOTI-003 | Lọc theo loại thông báo. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| NOTI-004 | Cung cấp notification API. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| NOTI-005 | Hỗ trợ email notification khi cần. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| NOTI-006 | Ghi audit activity. | P08 | P0; pending | Assert đúng hành vi yêu cầu; Golden snapshot/lineage/export + immutable/ownership |
| BILL-001 | Plans. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-002 | Subscriptions. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-003 | Usage metering. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-004 | Quota checking. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-005 | Billing history. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-006 | Payment provider integration. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-007 | Payment webhook verification. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-008 | Idempotent billing. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-009 | Theo dõi chi phí AI nội bộ. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| BILL-010 | Áp dụng hạn mức theo gói. | B05 | P1/P2 deferred; pending | Assert đúng hành vi yêu cầu; Webhook/usage/quota races + payment sandbox |
| FE-001 | Responsive desktop/tablet. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-002 | Mobile hỗ trợ các thao tác cơ bản. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-003 | Giao diện tiếng Việt. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-004 | Form validation. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-005 | API error handling. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-006 | Loading/empty/error states. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-007 | Server-side pagination. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-008 | Không lưu secrets trong client. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-009 | Route guard cho onboarding. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-010 | Không cho truy cập dashboard nếu chưa hoàn tất thiết lập bắt buộc. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-011 | Hiển thị automation mode hiện tại. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-012 | Hiển thị rõ auto-posted và user-approved entries. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-013 | Cảnh báo trước các thao tác quan trọng. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-014 | Hỗ trợ trạng thái job bất đồng bộ. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-015 | Hỗ trợ phát hiện dữ liệu đã thay đổi trong khi người dùng chỉnh sửa. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| FE-016 | Bảo đảm hiển thị tiền tệ và số liệu chính xác. | P09 | P0 FE dependency; pending | Assert đúng hành vi yêu cầu; FE E2E API thật, desktop/tablet/mobile và states |
| AC-001 | Tài khoản mới đăng nhập sẽ vào onboarding, không vào Dashboard. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-002 | Chưa hoàn tất Business Setup thì không thể hoàn tất onboarding. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-003 | Người dùng phải chọn automation mode trước khi vào ứng dụng. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-004 | Chế độ mặc định là HUMAN_IN_THE_LOOP. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-005 | Khi chọn FULL_AUTO, người dùng phải xác nhận đã hiểu cơ chế ghi sổ tự động. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-006 | Sau khi hoàn tất, hệ thống lưu thông tin cấu hình và chuyển đến Dashboard. | P03 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Onboarding API guard + FE navigation/consent |
| AC-007 | Một chứng từ hợp lệ và nghiệp vụ được policy cho phép có thể tạo bút toán POSTED mà không cần người dùng phê duyệt từng lần. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-008 | Chứng từ thiếu trường bắt buộc không được auto-post. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-009 | Bút toán không cân đối Nợ/Có bị từ chối. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-010 | Nghiệp vụ bị xác định là trùng không được auto-post. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-011 | Nếu kỳ kế toán đã khóa, auto-post phải thất bại an toàn. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-012 | Auto-post phải lưu posting_method=AUTO và policy version. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-013 | Khi policy trả REVIEW_REQUIRED, hệ thống tạo Review Queue item. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-014 | AI chỉ tạo đề xuất, không tự ghi sổ. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-015 | Người dùng có thể xem và chỉnh sửa đề xuất. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-016 | Chỉ sau khi người dùng phê duyệt và validation thành công, bút toán mới được POSTED. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-017 | Đề xuất bị từ chối không được ghi sổ. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-018 | Hệ thống lưu thông tin người phê duyệt. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-019 | Chuyển FULL_AUTO sang HUMAN_IN_THE_LOOP khiến các yêu cầu auto-post mới không được tự commit. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-020 | Chuyển sang FULL_AUTO không tự phê duyệt hàng loạt các đề xuất đang chờ. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-021 | Bút toán đã posted không bị thay đổi khi chuyển mode. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-022 | Lưu đầy đủ lịch sử thay đổi mode. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-023 | Các job đang chạy phải kiểm tra lại policy trước khi ghi sổ. | P04 + P07 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Two-mode acceptance + PG races + FE real API |
| AC-024 | Debit = Credit là điều kiện bắt buộc. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |
| AC-025 | Retry request không tạo bút toán trùng. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |
| AC-026 | Journal entry đã POSTED không được sửa trực tiếp. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |
| AC-027 | Trial Balance phải nhất quán với journal entries đã posted và số dư mở sổ. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |
| AC-028 | Báo cáo tài chính chỉ sử dụng dữ liệu ghi sổ hợp lệ. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |
| AC-029 | Người dùng có thể truy vết từ chỉ tiêu báo cáo về journal entry và chứng từ. | P04 + P08 + P09 | P0; pending | Assert đúng hành vi yêu cầu; Golden ledger/report + E2E drilldown/export |

## Yêu cầu không có mã — vẫn phải nghiệm thu

| SRS section | Phạm vi đầy đủ / phase / validation |
|---|---|
| §1–4 | One business supports multiple member accounts with three roles; 10 accounting principles; onboarding before operations; P01/02/03/04/07/08/09, E2E both modes |
| §7 Opening | CSV/XLSX/manual, dry-run validation, balanced/zero explicit confirm, immutable opening/provenance; P03.foundation→04→03.finalize; no double-count/turnover tests |
| §9 POLICY | Mọi condition hợp lệ/đủ field/not duplicate/schema/allowed type/account/balance/open period/no severe errors/tax/amount/review warning; enabled/types/max amount/required rules/review conditions/version/effective/enabled_by; P07 gate G4, decision reason tests |
| §11–23 Features | Tất cả features/screens trong từng module được phase tương ứng và FE09/backlog bao phủ; không gán advanced feature thành P0 đã done |
| §24–27 FE | Recommended stack chưa chọn; all public/onboarding/application routes và layout/shared/accounting/automation components tại P09; deferred routes capability-gated |
| §28–29 Architecture | 17 modules, clean layers, engine-only writer, resource authorization, atomic/idempotent jobs/posting, Decimal, prompt/rule versions; P01–10 dependency/import/PG integrity review |
| §30 Database | auth users/sessions/reset P02; business/access/onboarding/config/fiscal/COA/accounts/opening P02/03; accounting journals/lines/posting/adjustments/balance snapshots P04; document/files/versions/extracted/jobs/duplicates P05; AI execution/suggestion/prompt/model/usage P06; automation settings/policy/history/decision/exception/reviews/actions P07; report templates/versions/generation/snapshots/values + notifications/audit P08 (audit foundation P02); transactions/bank/reconciliation B01/02; copilot B04; connections/sync jobs/cursors/external/webhooks B03; subscriptions/usage B05; background_jobs/outbox P04/05. Migrations/FKs/unique guards tested PG |
| §31–32 Automation schemas | settings mode/enabled/policy/created/updated/enabled-at/by; decisions business/source/suggestion/policy/decision/reasons/evaluated/execution/journal; P03/07 migration/schema+API tests |
| §33 Integrity | FK/business unique/no floats/immutable ledger/business_id/locking/idempotency/audit/config-policy versions/encrypted connector tokens; P02–10/B03 DB guard+race+secret tests |
| §34–35 APIs | /api/v1 REST JSON OpenAPI auth/authorization/validation/error/pagination/idempotency/requestID/async; every target route below; P01 contracts before independent implementation |
| §36–40 Workflows | first setup P02/03/09; full auto P05/06/07/04/08; HITL same with review; mode switch P07; report draft/review/confirm/export P08/09; E2E across real APIs |
| §41 Security | HTTPS/password hashing/secure sessions/auth/resource ownership/business isolation/encrypted storage/secrets/rate limit/malware/input validation/audit/AI restrictions/injection/connector tokens/encrypted backup/retention; P02/05/06/10 and B03; negative matrix + scans + restore |
| §42 Performance | ordinary API p95<500ms at agreed G7 load, pagination, AI/report async, FE processing, dashboard queries; P05/08/09/10 workload/load report |
| §43 Reliability | atomic/idempotent posting, retry-safe jobs, DLQ/recovery, monitoring, backup/restore, ledger checks, provider failure no source loss/no partial accounting; P04/05/10 crash/race/drill evidence |
| §44 Audit | Login/config/mode/document edits/extraction/suggestions/policy/approval/auto/manual/reversal/close/report confirm/export; P02/P04 audit foundation throughout modules, all event coverage + immutable PG guard tests |
| §45 Privacy | Provider minimization, no cross business, private docs/no public URLs/short signed TTL/no sensitive logs, retention normal vs mandatory accounting archive; P02/05/06/10 G3/G5 security/privacy review |
| §46–50 AC | AC001–029 individual rows above, automated API+PG and FE API thật; do not substitute mocks for acceptance |
| §51–54 P0 roadmap | Foundation/onboarding, docs/extraction, accounting/automation, basic reporting + all FE screens delivered by P01–10; order ledger foundation before auto for safety |
| §55 P1/P2 | B01–B11: bank/recon/connectors/Copilot/advanced reports/billing/advanced policy/multi-business/firm workspace; each acceptance/deps explicit |
| XIII DoD1–13 | Business correct, API contract, migrations, validation, auth, unit/integration, logs/errors, FE true APIs, loading/empty/error, no ledger corruption, important audit, acceptance, standard accountant-reviewed dataset; P10 release evidence, every item required |
| XIV MVP | Register→business/config/opening/mode→upload/extract/suggestion→auto or review→GL/TB/report/export; modes independent+settings switch, real FE; product signoff P10 |

## API inventory §35 (base /api/v1)

| Method/path | Owner / release scope |
|---|---|
| `POST /auth/register` | P02; contract P01 |
| `POST /auth/login` | P02; contract P01 |
| `POST /auth/logout` | P02; contract P01 |
| `POST /auth/refresh` | P02; contract P01 |
| `GET /auth/me` | P02; contract P01 |
| `POST /auth/forgot-password` | P02; contract P01 |
| `GET /businesses/current/members` | P02; contract P01 |
| `POST /businesses/current/member-invitations` | P02; contract P01 |
| `PATCH /businesses/current/members/{user_id}` | P02; contract P01 |
| `DELETE /businesses/current/members/{user_id}` | P02; contract P01 |
| `POST /business-invitations/accept` | P02; contract P01 |
| `POST /businesses` | P02/P03; contract P01 |
| `GET /businesses/current` | P02/P03; contract P01 |
| `PATCH /businesses/current` | P02/P03; contract P01 |
| `GET /onboarding/status` | P02/P03; contract P01 |
| `PUT /onboarding/accounting-configuration` | P02/P03; contract P01 |
| `PUT /onboarding/opening-balances` | P02/P03; contract P01 |
| `POST /onboarding/complete` | P02/P03; contract P01 |
| `GET /automation/settings` | P07; contract P01 |
| `PUT /automation/settings` | P07; contract P01 |
| `POST /automation/mode/confirm` | P07; contract P01 |
| `GET /automation/history` | P07; contract P01 |
| `GET /automation/decisions` | P07; contract P01 |
| `GET /automation/exceptions` | P07; contract P01 |
| `POST /automation/pause` | P07; contract P01 |
| `POST /automation/resume` | P07; contract P01 |
| `POST /documents/uploads` | P05; contract P01 |
| `POST /documents/uploads/{id}/complete` | P05; contract P01 |
| `GET /documents` | P05; contract P01 |
| `GET /documents/{id}` | P05; contract P01 |
| `PATCH /documents/{id}/extracted-data` | P05; contract P01 |
| `POST /documents/{id}/process` | P05; contract P01 |
| `POST /documents/{id}/verify` | P05; contract P01 |
| `GET /documents/{id}/jobs` | P05; contract P01 |
| `POST /accounting-suggestions` | P06; contract P01 |
| `GET /accounting-suggestions` | P06; contract P01 |
| `GET /accounting-suggestions/{id}` | P06; contract P01 |
| `PATCH /accounting-suggestions/{id}` | P06; contract P01 |
| `POST /accounting-suggestions/{id}/submit` | P06; contract P01 |
| `GET /reviews` | P07; contract P01 |
| `GET /reviews/{id}` | P07; contract P01 |
| `POST /reviews/{id}/approve` | P07; contract P01 |
| `POST /reviews/{id}/reject` | P07; contract P01 |
| `GET /accounts` | P04; contract P01 |
| `POST /accounts` | P04; contract P01 |
| `GET /journal-entries` | P04; contract P01 |
| `POST /journal-entries` | P04; contract P01 |
| `GET /journal-entries/{id}` | P04; contract P01 |
| `PATCH /journal-entries/{id}` | P04; contract P01 |
| `POST /journal-entries/{id}/post` | P04; contract P01 |
| `POST /journal-entries/{id}/reverse` | P04; contract P01 |
| `GET /general-ledger` | P04; contract P01 |
| `GET /trial-balance` | P04; contract P01 |
| `GET /fiscal-periods` | P04; contract P01 |
| `POST /fiscal-periods/{id}/close` | P04; contract P01 |
| `GET /transactions` | B01/B02 deferred; contract P01 |
| `POST /transactions/imports` | B01/B02 deferred; contract P01 |
| `GET /reconciliations` | B01/B02 deferred; contract P01 |
| `POST /reconciliations/matches` | B01/B02 deferred; contract P01 |
| `POST /reconciliations/{id}/confirm` | B01/B02 deferred; contract P01 |
| `GET /reports/types` | P08; contract P01 |
| `POST /reports/generations` | P08; contract P01 |
| `GET /reports/generations/{id}` | P08; contract P01 |
| `GET /reports/{id}` | P08; contract P01 |
| `GET /reports/{id}/lineage` | P08; contract P01 |
| `POST /reports/{id}/confirm` | P08; contract P01 |
| `GET /reports/{id}/export` | P08; contract P01 |
| `POST /copilot/conversations` | B04 deferred; contract P01 |
| `GET /copilot/conversations` | B04 deferred; contract P01 |
| `GET /copilot/conversations/{id}` | B04 deferred; contract P01 |
| `POST /copilot/conversations/{id}/messages` | B04 deferred; contract P01 |
| `GET /integrations/catalog` | B03 deferred; contract P01 |
| `GET /integrations/connections` | B03 deferred; contract P01 |
| `POST /integrations/connections` | B03 deferred; contract P01 |
| `POST /integrations/{id}/sync` | B03 deferred; contract P01 |
| `GET /integrations/{id}/sync-jobs` | B03 deferred; contract P01 |
| `DELETE /integrations/connections/{id}` | B03 deferred; contract P01 |
| `GET /billing/plans` | B05 deferred; contract P01 |
| `GET /billing/subscription` | B05 deferred; contract P01 |
| `GET /billing/usage` | B05 deferred; contract P01 |
| `GET /billing/history` | B05 deferred; contract P01 |

## P05 sync-back evidence — 2026-10-18
P05 remains in-progress, acceptance pending real PostgreSQL/MinIO execution. See [progress report](../reports/phase-05-progress-2026-10-18.md). [x] phase checklist records implementation presence only. DOC-006 invoice matching and DOC-007/008/009/014 extraction integration remain partial/pending; EXT-001/011 remain P06 pending, preparation jobs do not satisfy AI execution. G5 cleanup/retention and production IAM/encryption remain open. No P03/P04 acceptance status changed in this sync-back.
