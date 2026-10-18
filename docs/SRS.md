# FINPILOT AI
# SOFTWARE REQUIREMENTS SPECIFICATION — VERSION 2.0

**Tên sản phẩm:** FinPilot AI  
**Loại sản phẩm:** Web Application — AI Accounting Assistant  
**Đối tượng:** Kế toán viên sử dụng phần mềm để quản lý nghiệp vụ kế toán của doanh nghiệp  
**Thị trường ban đầu:** Việt Nam  
**Tài liệu:** Software Requirements Specification (SRS)  
**Phiên bản:** 2.0  
**Ngày:** 17/10/2026

---

# PHẦN I. TỔNG QUAN SẢN PHẨM

## 1. Giới thiệu

FinPilot AI là ứng dụng trợ lý kế toán ứng dụng trí tuệ nhân tạo, hỗ trợ kế toán viên tự động hóa các công việc kế toán từ thu thập chứng từ, trích xuất dữ liệu, nhận diện nghiệp vụ, định khoản Nợ/Có, ghi sổ, đối soát đến lập báo cáo tài chính.

Người dùng có thể lựa chọn một trong hai chế độ:

**Full Automation:** AI tự động xử lý và đề xuất hạch toán. Hệ thống kiểm tra bằng các quy tắc kế toán và chính sách tự động hóa; những nghiệp vụ đủ điều kiện được tự động ghi sổ mà không cần phê duyệt từng lần.

**Human-in-the-loop:** AI xử lý và đề xuất hạch toán. Kế toán viên phải kiểm tra, chỉnh sửa nếu cần và phê duyệt trước khi hệ thống ghi sổ.

Hai chế độ sử dụng cùng một cơ sở dữ liệu, Accounting Engine và hệ thống báo cáo.

## 2. Mục tiêu

- Giảm thời gian nhập liệu kế toán.
- Tự động đọc hóa đơn và chứng từ.
- Đề xuất hạch toán phù hợp với cấu hình doanh nghiệp.
- Hỗ trợ tự động ghi sổ có kiểm soát.
- Cho phép người dùng lựa chọn mức độ tự động hóa.
- Giảm sai sót bằng các quy tắc kiểm tra nghiệp vụ.
- Quản lý sổ sách tập trung.
- Hỗ trợ đối soát dữ liệu.
- Tự động tổng hợp và lập báo cáo tài chính.
- Cho phép hỏi đáp và giải thích số liệu bằng AI.

## 3. Phạm vi sản phẩm

### 3.1. Người dùng và vai trò

MVP hỗ trợ ba vai trò nghiệp vụ trong một business. Mỗi người có tài khoản đăng nhập riêng; một business có thể có nhiều tài khoản thành viên. Vai trò thuộc quan hệ thành viên `(user_id, business_id)`, không thuộc toàn cục tài khoản. Mỗi thành viên có đúng một vai trò trong một business.

| Use case | Business Owner | Chief Accountant | Accounting Staff |
|---|---:|---:|---:|
| Xem dashboard, chứng từ AI, sổ cái, đối soát, báo cáo và lịch sử AI auto-posting | ✓ | ✓ | ✓ |
| Tải chứng từ lên và yêu cầu AI xử lý | ✓ | ✓ | ✓ |
| Quản lý lời mời, tài khoản thành viên và vai trò | ✓ | — | — |
| Tạo/sửa bút toán nháp | — | ✓ | ✓ |
| Duyệt bút toán | — | ✓ | — |
| Quản lý sổ cái và cấu hình kế toán | — | ✓ | — |
| Thực hiện đối soát ngân hàng | — | ✓ | ✓ |
| Xác nhận báo cáo tài chính | — | ✓ | — |
| Xác nhận automation policy | — | ✓ | — |
| Cho phép bật FULL_AUTO cho business | ✓ | — | — |

Business Owner quản lý thành viên và quyết định cấp quyền FULL_AUTO; Chief Accountant chịu trách nhiệm cấu hình và kiểm soát nghiệp vụ kế toán; Accounting Staff xử lý công việc được giao nhưng không thể tự duyệt bút toán hoặc xác nhận báo cáo. FULL_AUTO vẫn phải thỏa policy đã được Chief Accountant xác nhận và yêu cầu MFA/step-up theo AUTH-010.

Business Owner tạo lời mời đang chờ, gắn với đúng business, email chuẩn hóa và role dự kiến. Người nhận phải đăng nhập bằng email đã xác minh trùng địa chỉ được mời để chấp nhận; lời mời có token hash, hạn dùng, dùng một lần và có thể bị thu hồi. Chấp nhận lời mời và tạo membership là một transaction. Thay đổi/thu hồi vai trò phải được ghi audit. Mọi API, job, file và dữ liệu con đều kiểm tra membership và quyền theo business ở phía server. Tài khoản nội bộ FinPilot không tự có quyền truy cập nghiệp vụ. MVP chưa có Accounting Firm Workspace.

### 3.2. Các nguyên tắc

1. AI không trực tiếp được phép sửa dữ liệu sổ cái.
2. Mọi thao tác ghi sổ phải đi qua Accounting Engine.
3. Mọi bút toán đều phải cân đối Nợ/Có.
4. Chỉ nghiệp vụ đủ điều kiện mới được tự động ghi sổ.
5. Người dùng có thể thay đổi chế độ vận hành.
6. Các bút toán đã ghi sổ không bị sửa trực tiếp.
7. Mọi thay đổi quan trọng đều phải được ghi nhận lịch sử.
8. Báo cáo tài chính được tính toán từ dữ liệu kế toán đã ghi sổ, không dựa trên phép tính tự do của LLM.
9. Hệ thống phải truy vết được mỗi chỉ tiêu đến bút toán và chứng từ nguồn.
10. Chế độ Full Automation không loại bỏ trách nhiệm kiểm tra, chốt kỳ và xác nhận báo cáo tài chính cuối kỳ.

---

# PHẦN II. USER JOURNEY VÀ ONBOARDING

## 4. Luồng sử dụng lần đầu

Người dùng mới phải hoàn thành onboarding trước khi được truy cập các chức năng nghiệp vụ chính.

Luồng:

**Landing Page → Register/Login → Business Setup → Accounting Configuration → Opening Balances → Automation Mode Selection → Confirmation → Dashboard**

Có thể cho phép lưu bản nháp onboarding và tiếp tục ở lần đăng nhập sau.

Không cho phép ghi sổ hoặc chạy automation khi cấu hình bắt buộc chưa hoàn tất.

## 5. Authentication

**Module: AUTH**

### Frontend

- Register Page.
- Login Page.
- Forgot Password.
- Reset Password.
- Email Verification.
- User Profile.

### Backend Requirements

- AUTH-001: Đăng ký bằng email và mật khẩu.
- AUTH-002: Đăng nhập và cấp session.
- AUTH-003: Xác minh email.
- AUTH-004: Khôi phục mật khẩu.
- AUTH-005: Đăng xuất và thu hồi session.
- AUTH-006: Kiểm soát quyền truy cập dữ liệu doanh nghiệp.
- AUTH-007: Rate limit đăng nhập.
- AUTH-008: Quản lý session expiration.
- AUTH-009: Ghi log sự kiện bảo mật.
- AUTH-010: Hỗ trợ MFA cho tài khoản có khả năng thực hiện nghiệp vụ tự động quan trọng.
- AUTH-011: Business Owner mời, xem, đổi vai trò và thu hồi tài khoản thành viên của business mình.

## 6. Business Setup

**Module: BUSINESS**

### Frontend

Onboarding Step 1 — Thông tin doanh nghiệp:

- Tên doanh nghiệp.
- Mã số thuế.
- Địa chỉ.
- Email.
- Số điện thoại.
- Loại hình doanh nghiệp.
- Ngành nghề hoặc nhóm hoạt động chính.

### Backend Requirements

- BUS-001: Tạo Business Profile.
- BUS-002: Kiểm tra trường bắt buộc.
- BUS-003: Lưu thông tin doanh nghiệp.
- BUS-004: Liên kết doanh nghiệp với tài khoản người dùng.
- BUS-005: Cho phép chỉnh sửa các trường được phép.
- BUS-006: Ngăn truy cập chéo dữ liệu doanh nghiệp.
- BUS-007: Quản lý trạng thái onboarding.
- BUS-008: Một business hỗ trợ nhiều tài khoản thành viên; mỗi tài khoản có membership và một role riêng trong business.
- BUS-009: Enforce quyền theo Business Owner, Chief Accountant và Accounting Staff cho mọi API, job và tài nguyên thuộc business.

## 7. Accounting Configuration

**Module: CONFIG**

### Frontend

Onboarding Step 2 — Cấu hình kế toán:

- Chế độ kế toán áp dụng.
- Năm tài chính.
- Ngày bắt đầu và kết thúc kỳ kế toán.
- Đồng tiền hạch toán.
- Hệ thống tài khoản.
- Phương pháp kế toán áp dụng.
- Chính sách khấu hao/phân bổ nếu sử dụng.
- Cấu hình thuế và các lựa chọn cần thiết theo phạm vi nghiệp vụ.

### Backend Requirements

- CONFIG-001: Lưu accounting configuration.
- CONFIG-002: Khởi tạo hệ thống tài khoản phù hợp với chế độ được chọn.
- CONFIG-003: Quản lý fiscal year và fiscal periods.
- CONFIG-004: Kiểm tra cấu hình hợp lệ.
- CONFIG-005: Lưu phiên bản và ngày hiệu lực của cấu hình.
- CONFIG-006: Không tự động thay đổi cấu hình ảnh hưởng dữ liệu đã ghi sổ.
- CONFIG-007: Hỗ trợ thêm tài khoản chi tiết hợp lệ.
- CONFIG-008: Chỉ cung cấp các chế độ và mẫu báo cáo đã được triển khai, kiểm thử.

### Opening Balances

Onboarding Step 3 — Số dư đầu kỳ:

- Nhập số dư đầu kỳ.
- Import Excel/CSV.
- Kiểm tra số dư.
- Cảnh báo chênh lệch.
- Xác nhận số dư ban đầu.

**Quy tắc:** Không cho phép hệ thống tự suy đoán số dư đầu kỳ từ hóa đơn hoặc các giao dịch chưa đầy đủ.

---

# PHẦN III. AUTOMATION MODE SELECTION

## 8. Màn hình lựa chọn chế độ trước khi vào ứng dụng

**Module: AUTO**

Sau khi hoàn thành cấu hình kế toán và số dư đầu kỳ, người dùng bắt buộc đi qua màn hình:

**Choose Your Automation Mode**

Màn hình cung cấp hai lựa chọn.

### Option A — Full Automation

**Tên hiển thị:** Full Automation

**Mô tả:** AI tự động xử lý, kiểm tra và ghi sổ những nghiệp vụ đủ điều kiện, không cần duyệt từng lần.

Luồng:

1. Tiếp nhận chứng từ hoặc giao dịch.
2. AI trích xuất và chuẩn hóa dữ liệu.
3. AI nhận diện nghiệp vụ và đề xuất định khoản.
4. Backend kiểm tra tính hợp lệ của dữ liệu.
5. Accounting Engine kiểm tra các quy tắc kế toán.
6. Automation Policy Engine xác định nghiệp vụ có đủ điều kiện tự ghi sổ không.
7. Nếu đủ điều kiện, hệ thống tự động ghi sổ.
8. Nếu không đủ điều kiện, chuyển sang Review Queue.
9. Cập nhật sổ cái và dữ liệu báo cáo.
10. Ghi audit log toàn bộ quá trình.

**Lưu ý:** Không có nghĩa tất cả nghiệp vụ đều được tự động ghi sổ. Một nghiệp vụ chỉ được tự động hoàn tất khi đáp ứng các điều kiện bắt buộc.

### Option B — Human-in-the-loop

**Tên hiển thị:** Human-in-the-loop

**Mô tả:** AI xử lý và đề xuất, kế toán kiểm tra và phê duyệt trước khi ghi sổ.

Luồng:

1. Tiếp nhận chứng từ hoặc giao dịch.
2. AI trích xuất dữ liệu.
3. AI nhận diện nghiệp vụ.
4. AI đề xuất định khoản Nợ/Có.
5. Backend kiểm tra tính hợp lệ.
6. Đưa đề xuất vào Pending Review.
7. Kế toán kiểm tra chứng từ và bút toán.
8. Kế toán có thể chỉnh sửa, phê duyệt hoặc từ chối.
9. Nếu được phê duyệt và vượt qua kiểm tra tại thời điểm ghi sổ, Accounting Engine ghi nhận bút toán.
10. Cập nhật sổ sách và dữ liệu báo cáo.

### Frontend Requirements

- AUTO-FE-001: Hiển thị hai lựa chọn dưới dạng radio cards.
- AUTO-FE-002: Giải thích ngắn gọn sự khác biệt giữa hai chế độ.
- AUTO-FE-003: Hiển thị luồng xử lý tương ứng.
- AUTO-FE-004: Mặc định lựa chọn Human-in-the-loop.
- AUTO-FE-005: Chỉ cho phép tiếp tục sau khi người dùng xác nhận.
- AUTO-FE-006: Khi chọn Full Automation, hiển thị cảnh báo và chính sách tự động ghi sổ.
- AUTO-FE-007: Có checkbox xác nhận đã hiểu cơ chế tự động ghi sổ.
- AUTO-FE-008: Hiển thị kết quả cấu hình tại màn hình xác nhận cuối.
- AUTO-FE-009: Cho phép đổi chế độ sau này qua Settings.
- AUTO-FE-010: Không mô tả Full Automation như cam kết không bao giờ cần kế toán kiểm tra.

### Backend Requirements

- AUTO-001: Lưu automation_mode cho doanh nghiệp.
- AUTO-002: Hỗ trợ hai giá trị FULL_AUTO và HUMAN_IN_THE_LOOP.
- AUTO-003: Mặc định HUMAN_IN_THE_LOOP.
- AUTO-004: Hỗ trợ API xem/chỉnh sửa automation configuration.
- AUTO-005: Lưu lịch sử thay đổi chế độ.
- AUTO-006: Lưu user ID, timestamp và phiên bản policy.
- AUTO-007: Không thay đổi các bút toán đã posted khi đổi mode.
- AUTO-008: Dừng auto-posting khi chế độ được chuyển về HUMAN_IN_THE_LOOP.
- AUTO-009: Yêu cầu kiểm tra lại mode và policy ngay trước khi ghi sổ.
- AUTO-010: Bảo đảm cấu hình phù hợp với trạng thái onboarding.
- AUTO-011: Giới hạn quyền đổi chế độ cho chủ tài khoản hợp lệ.
- AUTO-012: Nếu auto-posting bị tắt trong lúc job đang chạy, job phải kiểm tra lại trước khi commit.

## 9. Full Automation Policy

**Module: POLICY**

Full Automation phải có một Policy Engine độc lập với AI.

### Chính sách cơ bản

Các điều kiện cần kiểm tra:

- Chứng từ hợp lệ.
- Thông tin bắt buộc đầy đủ.
- Chứng từ không bị xác định là trùng.
- Dữ liệu trích xuất đã vượt qua validation.
- Loại nghiệp vụ nằm trong phạm vi hỗ trợ.
- Tài khoản kế toán hợp lệ.
- Tổng Nợ bằng tổng Có.
- Kỳ kế toán cho phép ghi sổ.
- Không có lỗi dữ liệu nghiêm trọng.
- Không vi phạm quy tắc thuế/kế toán đã được cấu hình.
- Không vượt giới hạn hoặc chính sách tự động hóa.
- Không có cảnh báo nghiệp vụ thuộc nhóm bắt buộc xem xét.

### Policy Configuration

Backend cần hỗ trợ:

- auto_post_enabled.
- allowed_transaction_types.
- maximum_auto_post_amount.
- required_validation_rules.
- review_required_conditions.
- policy_version.
- effective_at.
- enabled_by.

MVP có thể chỉ cung cấp một bộ chính sách an toàn mặc định, không bắt buộc hiển thị toàn bộ các tham số nâng cao.

### Auto-post Decision

Kết quả đánh giá chính sách:

- ELIGIBLE.
- REVIEW_REQUIRED.
- BLOCKED.

**ELIGIBLE:** Có thể tự động ghi sổ.

**REVIEW_REQUIRED:** Phải chuyển cho người dùng kiểm tra.

**BLOCKED:** Có lỗi nghiêm trọng; không cho ghi sổ cho đến khi khắc phục.

Không được cho LLM tự quyết định bỏ qua bất kỳ validation rule nào.

## 10. Automation Mode Switching

Người dùng có thể thay đổi chế độ trong Settings → Automation.

### Requirements

- AUTO-SW-001: Hiển thị chế độ hiện tại.
- AUTO-SW-002: Cho phép chuyển FULL_AUTO sang HUMAN_IN_THE_LOOP.
- AUTO-SW-003: Cho phép chuyển HUMAN_IN_THE_LOOP sang FULL_AUTO sau xác nhận.
- AUTO-SW-004: Lưu audit log khi đổi mode.
- AUTO-SW-005: Chế độ mới áp dụng cho bước quyết định ghi sổ kể từ khi thay đổi có hiệu lực.
- AUTO-SW-006: Các đề xuất đang xử lý được kiểm tra lại theo chính sách hiện hành trước khi ghi sổ.
- AUTO-SW-007: Không tự động phê duyệt hàng loạt các đề xuất cũ khi người dùng bật Full Automation.
- AUTO-SW-008: Không đảo các bút toán đã ghi sổ khi người dùng tắt Full Automation.
- AUTO-SW-009: Cho phép tạm dừng auto-posting khi phát hiện lỗi nghiêm trọng.

---

# PHẦN IV. CÁC CHỨC NĂNG CỦA ỨNG DỤNG

## 11. Dashboard

**Module: DASH**

### Features

- Tổng doanh thu trong kỳ.
- Tổng chi phí trong kỳ.
- Lợi nhuận tạm tính.
- Số dư tiền và tương đương tiền.
- Công nợ phải thu.
- Công nợ phải trả.
- Số chứng từ chờ xử lý.
- Số đề xuất chờ duyệt.
- Số bút toán tự động đã ghi sổ.
- Cảnh báo và lỗi kế toán.
- Biểu đồ doanh thu và chi phí.
- Tình trạng kết nối dữ liệu.

### Frontend

- KPI Cards.
- Revenue/Expense Chart.
- Recent Transactions.
- Recent Documents.
- Pending Reviews.
- Automation Status Card.
- Alerts.

### Backend

- DASH-001: Tổng hợp số liệu từ dữ liệu kế toán đã posted.
- DASH-002: Trả về KPI theo kỳ.
- DASH-003: Trả về dữ liệu biểu đồ.
- DASH-004: Thống kê AI jobs.
- DASH-005: Thống kê auto-posted và manually approved entries.
- DASH-006: Lọc dữ liệu theo business.
- DASH-007: Cache dữ liệu thống kê phù hợp.
- DASH-008: Phân biệt dữ liệu chính thức và dữ liệu dự kiến.

---

## 12. Document Management

**Module: DOC**

### Features

- Upload hóa đơn/chứng từ.
- Upload nhiều file cùng lúc.
- Hỗ trợ PDF, XML, PNG, JPG.
- Xem chứng từ gốc.
- Tải chứng từ xuống.
- Chỉnh sửa thông tin trích xuất.
- Tìm kiếm và lọc.
- Phát hiện chứng từ trùng.
- Theo dõi trạng thái xử lý.
- Xem lịch sử chỉnh sửa.
- Xem bút toán liên kết với chứng từ.

### Frontend Screens

- Documents List.
- Document Upload.
- Document Detail.
- Document Review.
- Duplicate Warning.

### Backend Requirements

- DOC-001: Upload tài liệu.
- DOC-002: Validate file type và file size.
- DOC-003: Lưu file gốc trong Object Storage.
- DOC-004: Tạo document record.
- DOC-005: Kiểm tra checksum.
- DOC-006: Kiểm tra dấu hiệu trùng theo thông tin nghiệp vụ.
- DOC-007: Tạo AI extraction job.
- DOC-008: Lưu extracted data.
- DOC-009: Lưu lịch sử chỉnh sửa.
- DOC-010: Cung cấp signed URL có thời hạn.
- DOC-011: Quản lý trạng thái chứng từ.
- DOC-012: Hỗ trợ retry job.
- DOC-013: Kiểm tra file độc hại.
- DOC-014: Phân tách chứng từ gốc và dữ liệu được xác nhận.

### Document Status

- UPLOADED
- PROCESSING
- REVIEW_REQUIRED
- VERIFIED
- FAILED
- ARCHIVED

---

## 13. AI Document Extraction

**Module: EXTRACTION**

### Features

AI đọc chứng từ và trích xuất các thông tin:

- Loại chứng từ.
- Số hóa đơn.
- Ngày phát hành.
- Nhà cung cấp.
- Người mua.
- Mã số thuế.
- Danh sách hàng hóa/dịch vụ.
- Giá trị trước thuế.
- Thuế.
- Tổng tiền.
- Đơn vị tiền tệ.
- Phương thức thanh toán nếu xác định được.

### Backend

- EXT-001: Nhận job.
- EXT-002: Ưu tiên đọc cấu trúc XML nếu tài liệu là hóa đơn XML hợp lệ.
- EXT-003: Sử dụng OCR/Vision khi cần.
- EXT-004: Trả về structured JSON.
- EXT-005: Validate JSON schema.
- EXT-006: Chuẩn hóa dữ liệu.
- EXT-007: Phát hiện missing fields.
- EXT-008: Kiểm tra tính nhất quán số liệu.
- EXT-009: Lưu model version.
- EXT-010: Lưu execution metadata.
- EXT-011: Hỗ trợ retry.
- EXT-012: Không tự bịa thông tin còn thiếu.
- EXT-013: Cảnh báo trường dữ liệu không đáng tin cậy.

---

## 14. AI Accounting Suggestions

**Module: AI_ACCOUNTING**

### Features

Từ hóa đơn hoặc giao dịch, hệ thống hỗ trợ:

- Phân loại nghiệp vụ kế toán.
- Xác định doanh thu, chi phí, công nợ, tài sản.
- Đề xuất tài khoản Nợ/Có.
- Đề xuất số tiền tương ứng.
- Đề xuất bút toán nhiều dòng.
- Giải thích lý do hạch toán.
- Hiển thị chứng từ nguồn.
- Hiển thị cảnh báo nghiệp vụ.
- Cho phép người dùng chỉnh sửa.
- Chuyển kết quả sang luồng xử lý phù hợp.

### Backend Requirements

- AIA-001: Nhận dữ liệu chứng từ/giao dịch.
- AIA-002: Tải accounting configuration.
- AIA-003: Tải chart of accounts.
- AIA-004: Tạo đề xuất hạch toán.
- AIA-005: Validate account codes.
- AIA-006: Validate Debit/Credit.
- AIA-007: Kiểm tra tính hợp lệ của dữ liệu nguồn.
- AIA-008: Lưu AI explanation.
- AIA-009: Lưu model/prompt version.
- AIA-010: Không tự post journal entry.
- AIA-011: Gửi đề xuất đến Workflow/Policy Engine.
- AIA-012: Cho phép cập nhật bản nháp.
- AIA-013: Tránh tạo đề xuất gây ghi sổ trùng.
- AIA-014: Lưu version của source data.

### Business Rules

AI chịu trách nhiệm đề xuất.

Accounting Engine chịu trách nhiệm quyết định bút toán có hợp lệ để ghi sổ.

---

## 15. Review Queue

**Module: REVIEW**

### Features

Danh sách các nghiệp vụ cần kế toán kiểm tra.

Trong Human-in-the-loop:

- Mọi bút toán phải qua Review Queue trước khi ghi sổ.

Trong Full Automation:

- Chỉ các nghiệp vụ không đủ điều kiện tự động hoặc được policy đánh dấu review mới vào Review Queue.

### Frontend

Review Queue hiển thị:

- Chứng từ nguồn.
- Ngày.
- Số tiền.
- Loại nghiệp vụ.
- Bút toán đề xuất.
- Cảnh báo.
- Lý do cần kiểm tra.
- Approve.
- Edit.
- Reject.
- Request Reprocessing.

### Backend

- REV-001: Tạo review request.
- REV-002: Lưu lý do yêu cầu review.
- REV-003: Cho phép chỉnh sửa bản nháp.
- REV-004: Xác nhận phê duyệt.
- REV-005: Validate lại trước khi ghi sổ.
- REV-006: Hỗ trợ từ chối.
- REV-007: Ghi audit log.
- REV-008: Chống approve trùng.
- REV-009: Phát hiện dữ liệu thay đổi trong khi review.
- REV-010: Chỉ chủ tài khoản hợp lệ được phê duyệt.

---

## 16. Accounting Engine

**Module: ACCOUNTING**

### Chức năng

- Hệ thống tài khoản.
- Nhật ký chung.
- Sổ cái.
- Bảng cân đối số phát sinh.
- Số dư đầu kỳ.
- Bút toán điều chỉnh.
- Kỳ kế toán.
- Đóng kỳ.
- Truy vết chứng từ.

### Backend Requirements

- ACC-001: Quản lý Chart of Accounts.
- ACC-002: Tạo journal entry draft.
- ACC-003: Validate journal entry lines.
- ACC-004: Bắt buộc tổng Debit = Credit theo cơ sở hạch toán.
- ACC-005: Kiểm tra tài khoản đang hoạt động.
- ACC-006: Kiểm tra fiscal period.
- ACC-007: Kiểm tra chứng từ nguồn và nguy cơ duplicate.
- ACC-008: Ghi sổ qua database transaction nguyên tử.
- ACC-009: Hỗ trợ auto-posting.
- ACC-010: Hỗ trợ posting sau user approval.
- ACC-011: Lưu posting actor.
- ACC-012: Lưu automation policy version nếu auto-posted.
- ACC-013: Không sửa trực tiếp posted entries.
- ACC-014: Hỗ trợ reversal/correction.
- ACC-015: Tính General Ledger.
- ACC-016: Tính Trial Balance.
- ACC-017: Quản lý period close.
- ACC-018: Chặn posting vào kỳ khóa.
- ACC-019: Idempotent posting.
- ACC-020: Truy vết đến chứng từ và dữ liệu nguồn.
- ACC-021: Kiểm soát đồng thời khi nhiều job yêu cầu post.
- ACC-022: Sử dụng Decimal/Numeric chính xác.
- ACC-023: Hỗ trợ kiểm tra nhất quán ledger và các bảng tổng hợp.
- ACC-024: Quản lý bút toán liên quan đến nhiều loại tiền tệ khi tính năng đó được triển khai.

### Journal Entry Lifecycle

- DRAFT
- REVIEW_REQUIRED
- APPROVED
- POSTED
- REJECTED
- REVERSED

Cần lưu riêng:

- posting_method = AUTO hoặc MANUAL_APPROVAL
- posted_by_type = SYSTEM hoặc USER
- posted_at
- approved_by
- approval_reference
- automation_policy_version

Một bút toán tự động ghi sổ vẫn có trạng thái POSTED; không nên coi AUTO_POSTED là trạng thái độc lập vì đó là phương thức ghi sổ, không phải lifecycle state.

---

## 17. Transaction Management

**Module: TXN**

### Features

- Danh sách giao dịch.
- Thu và chi.
- Import CSV/Excel.
- Tìm kiếm giao dịch.
- Phân loại giao dịch.
- Liên kết giao dịch với chứng từ.
- Xem trạng thái hạch toán.
- Xem nguồn giao dịch.

### Backend

- TXN-001: Tạo/import transaction.
- TXN-002: Chuẩn hóa transaction data.
- TXN-003: Phát hiện duplicate.
- TXN-004: Liên kết transaction với document.
- TXN-005: Phân loại giao dịch.
- TXN-006: Đồng bộ trạng thái xử lý.
- TXN-007: Truy xuất bút toán liên quan.
- TXN-008: Hỗ trợ import bất đồng bộ.

---

## 18. Bank Reconciliation

**Module: RECON**

### Features

- Nhập/sync giao dịch ngân hàng.
- So sánh với giao dịch kế toán.
- Gợi ý matching.
- Xác nhận đối soát.
- Danh sách unmatched.
- Phát hiện sai lệch.
- Xem lịch sử đối soát.

### Backend

- REC-001: Nhận dữ liệu ngân hàng.
- REC-002: Chuẩn hóa thông tin.
- REC-003: Đề xuất match theo số tiền, ngày và nội dung.
- REC-004: Hỗ trợ matching 1-1.
- REC-005: Hỗ trợ matching nhiều giao dịch trong phiên bản mở rộng.
- REC-006: Ngăn đối soát trùng.
- REC-007: Lưu trạng thái matching.
- REC-008: Cung cấp exception list.
- REC-009: Audit reconciliation.
- REC-010: Không tự xác nhận match có rủi ro chỉ dựa trên AI similarity.

---

## 19. Financial Reporting

**Module: REPORTING**

### Báo cáo

- Bảng cân đối kế toán.
- Báo cáo kết quả hoạt động kinh doanh.
- Báo cáo lưu chuyển tiền tệ.
- Thuyết minh báo cáo tài chính.
- Bảng cân đối số phát sinh.
- Sổ cái.
- Nhật ký chung.
- Báo cáo công nợ.

Việc hỗ trợ từng mẫu báo cáo phụ thuộc phạm vi chế độ kế toán đã triển khai.

### Frontend

- Reports List.
- Report Type.
- Date/Period Filter.
- Report Preview.
- Validation Warnings.
- Source Drill-down.
- Export PDF.
- Export Excel.
- Report History.

### Backend

- RPT-001: Đọc dữ liệu từ Accounting Engine.
- RPT-002: Tổng hợp theo fiscal period.
- RPT-003: Mapping account balances sang report lines.
- RPT-004: Validate dữ liệu báo cáo.
- RPT-005: Tính các chỉ tiêu bằng deterministic rules.
- RPT-006: Lưu report snapshot.
- RPT-007: Export PDF.
- RPT-008: Export Excel.
- RPT-009: Lưu report generation history.
- RPT-010: Hỗ trợ truy vết các chỉ tiêu.
- RPT-011: Cảnh báo thiếu dữ liệu.
- RPT-012: Hỗ trợ manual review và confirmation.
- RPT-013: Không dùng LLM tự tính toán chỉ tiêu chính thức.
- RPT-014: Hỗ trợ report templates có version.
- RPT-015: Phân biệt report draft và report đã được xác nhận.

### Report Automation

Full Automation có thể tự cập nhật số liệu tổng hợp và tạo bản nháp báo cáo sau khi có bút toán mới.

Tuy nhiên, xác nhận, khóa kỳ và phát hành báo cáo chính thức vẫn phải tuân theo chính sách kiểm soát nghiệp vụ và yêu cầu pháp lý áp dụng.

---

## 20. AI Accounting Copilot

**Module: COPILOT**

### Features

Chatbot cho phép hỏi đáp bằng ngôn ngữ tự nhiên:

- Doanh thu tháng này bao nhiêu?
- Chi phí nào cao nhất?
- Có bao nhiêu hóa đơn chưa xử lý?
- Có giao dịch nào bất thường?
- Tổng công nợ hiện tại là bao nhiêu?
- Những bút toán nào được tự động ghi sổ?
- Tại sao một chứng từ cần kiểm tra?
- Giải thích một chỉ tiêu trên báo cáo tài chính.

### Backend

- COP-001: Quản lý chat conversations.
- COP-002: Lưu message history.
- COP-003: Streaming AI response.
- COP-004: Authorized tool calling.
- COP-005: Query structured accounting data.
- COP-006: Retrieve document references.
- COP-007: Truy xuất report lineage.
- COP-008: Hạn chế quyền dữ liệu theo business.
- COP-009: Chống prompt injection.
- COP-010: Log AI usage.
- COP-011: Trả về source references.
- COP-012: Không thực hiện mutation kế toán từ chat trong MVP.
- COP-013: Nêu rõ kỳ dữ liệu dùng trong câu trả lời.

---

## 21. Integration Management

**Module: INTEGRATION**

### Nguồn dữ liệu

- Banking API được hỗ trợ.
- Hóa đơn điện tử.
- POS.
- Phần mềm bán hàng.
- Website thương mại điện tử.
- Payment gateway.
- Email.
- ERP.
- CSV/Excel.

### Frontend

- Integration Catalog.
- Connect.
- Disconnect.
- Connection Status.
- Last Sync.
- Manual Sync.
- Sync History.
- Error Log.

### Backend

- INT-001: Quản lý connector.
- INT-002: Secure credentials.
- INT-003: OAuth/cơ chế cấp quyền tương ứng nếu có.
- INT-004: Manual sync.
- INT-005: Scheduled sync.
- INT-006: Sync cursor.
- INT-007: Retry.
- INT-008: Idempotent import.
- INT-009: Webhook support.
- INT-010: Lưu external ID.
- INT-011: Normalization.
- INT-012: Audit connection activities.
- INT-013: Kiểm soát quyền truy cập và phạm vi đồng bộ.

Không được hiển thị một connector ở trạng thái hoạt động nếu tích hợp chưa được triển khai và kiểm thử.

---

## 22. Notifications & Activity History

**Module: NOTIFICATION**

### Features

- Thông báo hóa đơn được xử lý.
- Thông báo nghiệp vụ cần kiểm tra.
- Thông báo auto-posting thành công.
- Thông báo auto-posting bị chặn.
- Thông báo đồng bộ thất bại.
- Thông báo báo cáo hoàn thành.
- Thông báo sự cố nghiêm trọng.

### Backend

- NOTI-001: Tạo notification.
- NOTI-002: Read/unread.
- NOTI-003: Lọc theo loại thông báo.
- NOTI-004: Cung cấp notification API.
- NOTI-005: Hỗ trợ email notification khi cần.
- NOTI-006: Ghi audit activity.

---

## 23. Subscription & Usage

**Module: BILLING**

### Features

- Xem gói đang sử dụng.
- Xem số lượng chứng từ đã xử lý.
- Xem AI usage.
- Theo dõi quota.
- Xem billing history.
- Nâng/hạ gói.
- Mua thêm lượt xử lý nếu được hỗ trợ.

### Backend

- BILL-001: Plans.
- BILL-002: Subscriptions.
- BILL-003: Usage metering.
- BILL-004: Quota checking.
- BILL-005: Billing history.
- BILL-006: Payment provider integration.
- BILL-007: Payment webhook verification.
- BILL-008: Idempotent billing.
- BILL-009: Theo dõi chi phí AI nội bộ.
- BILL-010: Áp dụng hạn mức theo gói.

---

# PHẦN V. FRONTEND SPECIFICATION

## 24. Frontend Technology

Recommended:

- Next.js.
- TypeScript.
- React.
- Tailwind CSS.
- shadcn/ui.
- TanStack Query.
- React Hook Form.
- Zod.
- TanStack Table.
- Recharts.
- PDF Viewer.
- OpenAPI-generated API client.

## 25. Frontend Route Structure

### Public

- /
- /login
- /register
- /forgot-password
- /reset-password

### Onboarding

- /onboarding/business
- /onboarding/accounting
- /onboarding/opening-balances
- /onboarding/automation
- /onboarding/confirmation

### Application

- /dashboard
- /documents
- /documents/[id]
- /accounting/suggestions
- /accounting/review
- /accounting/journal-entries
- /accounting/accounts
- /accounting/general-ledger
- /accounting/trial-balance
- /transactions
- /reconciliation
- /reports
- /reports/[id]
- /copilot
- /integrations
- /notifications
- /billing
- /settings/profile
- /settings/business
- /settings/accounting
- /settings/automation

## 26. Frontend Components

### Layout

- AppShell.
- Sidebar.
- Header.
- Breadcrumbs.
- PageTitle.
- UserMenu.

### Shared

- DataTable.
- FilterBar.
- SearchBar.
- DateRangePicker.
- CurrencyDisplay.
- StatusBadge.
- FileUploader.
- PDFViewer.
- ConfirmDialog.
- LoadingSkeleton.
- EmptyState.
- ErrorState.
- NotificationBell.

### Accounting

- JournalEntryEditor.
- AccountSelector.
- DebitCreditTable.
- DocumentReviewPanel.
- AccountingSuggestionCard.
- ApprovalActions.
- LedgerTable.
- ReportViewer.
- ReportExportMenu.

### Automation

- AutomationModeSelector.
- AutomationModeCard.
- AutomationPolicySummary.
- AutomationStatusBadge.
- ReviewRequiredAlert.
- AutomationHistory.
- AutoPostingConfirmation.

## 27. Frontend Behavior

- FE-001: Responsive desktop/tablet.
- FE-002: Mobile hỗ trợ các thao tác cơ bản.
- FE-003: Giao diện tiếng Việt.
- FE-004: Form validation.
- FE-005: API error handling.
- FE-006: Loading/empty/error states.
- FE-007: Server-side pagination.
- FE-008: Không lưu secrets trong client.
- FE-009: Route guard cho onboarding.
- FE-010: Không cho truy cập dashboard nếu chưa hoàn tất thiết lập bắt buộc.
- FE-011: Hiển thị automation mode hiện tại.
- FE-012: Hiển thị rõ auto-posted và user-approved entries.
- FE-013: Cảnh báo trước các thao tác quan trọng.
- FE-014: Hỗ trợ trạng thái job bất đồng bộ.
- FE-015: Hỗ trợ phát hiện dữ liệu đã thay đổi trong khi người dùng chỉnh sửa.
- FE-016: Bảo đảm hiển thị tiền tệ và số liệu chính xác.

---

# PHẦN VI. BACKEND SPECIFICATION

## 28. Backend Architecture

Recommended: **Modular Monolith**.

Các module:

1. Auth.
2. Business.
3. Accounting Configuration.
4. Automation Policy.
5. Documents.
6. AI Extraction.
7. AI Accounting.
8. Review Workflow.
9. Accounting Engine.
10. Transactions.
11. Reconciliation.
12. Reporting.
13. Copilot.
14. Integrations.
15. Notifications.
16. Billing.
17. Audit.

### Suggested Technology

- Python + FastAPI.
- PostgreSQL.
- SQLAlchemy.
- Alembic.
- Redis.
- Celery hoặc background worker tương đương.
- S3-compatible Object Storage.
- Pydantic.
- OpenAPI.
- Docker.
- Structured Logging.
- OpenTelemetry-compatible monitoring.

FastAPI là lựa chọn đề xuất, không phải yêu cầu bắt buộc.

## 29. Backend Design Principles

- Phân tách Controller/API, Service, Domain Logic và Repository.
- Không đặt business logic quan trọng trong API routes.
- Mỗi module có trách nhiệm rõ ràng.
- AI adapters không được thao tác trực tiếp trên ledger.
- Accounting Engine là nơi duy nhất thực hiện posting.
- Automation Policy Engine quyết định điều kiện auto-post.
- Mọi resource phải được kiểm tra quyền sở hữu business.
- Posting phải atomic và idempotent.
- Background jobs phải retry an toàn.
- Tiền tệ phải dùng Decimal/Numeric.
- Không hardcode prompt hoặc accounting rules trong API handler.
- Accounting rules phải có version.

---

# PHẦN VII. DATABASE SPECIFICATION

## 30. Core Tables

### Authentication

- users
- sessions
- password_reset_tokens

### Business

- businesses
- user_business_access
- onboarding_progress
- accounting_configurations
- fiscal_years
- fiscal_periods
- chart_of_accounts
- accounts
- opening_balances

### Automation

- automation_settings
- automation_policy_versions
- automation_mode_history
- automation_decisions
- automation_exceptions

### Documents

- documents
- document_files
- document_versions
- extracted_documents
- extraction_jobs
- document_duplicate_checks

### AI

- ai_executions
- ai_suggestions
- ai_prompt_versions
- ai_model_configurations
- ai_usage_records

### Accounting

- journal_entries
- journal_entry_lines
- posting_records
- accounting_adjustments
- account_balance_snapshots

### Review

- review_requests
- review_actions

### Transactions

- transactions
- bank_transactions
- reconciliation_matches

### Reporting

- report_templates
- report_template_versions
- report_generations
- report_snapshots
- report_line_values

### Copilot

- copilot_conversations
- copilot_messages

### Integrations

- integration_connections
- sync_jobs
- sync_cursors
- external_records
- webhook_events

### Operations

- notifications
- audit_logs
- background_jobs
- subscriptions
- usage_events

## 31. Automation Settings Schema

Các trường cốt lõi:

- id
- business_id
- mode
- auto_post_enabled
- policy_version_id
- created_at
- updated_at
- enabled_at
- enabled_by

**mode enum:**

- FULL_AUTO
- HUMAN_IN_THE_LOOP

## 32. Automation Decision Schema

Mỗi lần hệ thống đánh giá tự động ghi sổ phải tạo decision record:

- id
- business_id
- source_type
- source_id
- suggestion_id
- policy_version_id
- decision
- decision_reasons
- evaluated_at
- execution_status
- journal_entry_id

**decision enum:**

- ELIGIBLE
- REVIEW_REQUIRED
- BLOCKED

Trường này rất quan trọng để giải thích tại sao AI có hoặc không có quyền ghi sổ một nghiệp vụ.

## 33. Database Integrity

- Foreign keys hợp lệ.
- Unique constraints theo phạm vi business.
- Không dùng floating-point cho tiền.
- Ledger entries đã posted phải bất biến.
- Có business_id trên dữ liệu cần cách ly.
- Có optimistic locking hoặc transaction locking khi cần.
- Có idempotency constraints.
- Có audit history.
- Có versioning cho cấu hình kế toán và policy.
- Không lưu API keys của connector dưới dạng plaintext.

---

# PHẦN VIII. API SPECIFICATION

## 34. API Standards

Base URL: `/api/v1`

- REST API.
- JSON.
- OpenAPI schema.
- Authentication.
- Authorization.
- Request validation.
- Standard error format.
- Pagination.
- Idempotency keys.
- Request ID.
- Async jobs cho nghiệp vụ dài.

## 35. Required APIs

### Authentication

- POST /auth/register
- POST /auth/login
- POST /auth/logout
- POST /auth/refresh
- GET /auth/me
- POST /auth/forgot-password

### Business & Onboarding

- POST /businesses
- GET /businesses/current
- PATCH /businesses/current
- GET /businesses/current/members
- POST /businesses/current/member-invitations
- PATCH /businesses/current/members/{user_id}
- DELETE /businesses/current/members/{user_id}
- DELETE /business-invitations/{invitation_id}
- POST /business-invitations/accept
- GET /onboarding/status
- PUT /onboarding/accounting-configuration
- PUT /onboarding/opening-balances
- POST /onboarding/complete

### Automation

- GET /automation/settings
- PUT /automation/settings
- POST /automation/mode/confirm
- GET /automation/history
- GET /automation/decisions
- GET /automation/exceptions
- POST /automation/pause
- POST /automation/resume

### Documents

- POST /documents/uploads
- POST /documents/uploads/{id}/complete
- GET /documents
- GET /documents/{id}
- PATCH /documents/{id}/extracted-data
- POST /documents/{id}/process
- POST /documents/{id}/verify
- GET /documents/{id}/jobs

### AI Accounting

- POST /accounting-suggestions
- GET /accounting-suggestions
- GET /accounting-suggestions/{id}
- PATCH /accounting-suggestions/{id}
- POST /accounting-suggestions/{id}/submit

### Review

- GET /reviews
- GET /reviews/{id}
- POST /reviews/{id}/approve
- POST /reviews/{id}/reject

### Accounting

- GET /accounts
- POST /accounts
- GET /journal-entries
- POST /journal-entries
- GET /journal-entries/{id}
- PATCH /journal-entries/{id}
- POST /journal-entries/{id}/post
- POST /journal-entries/{id}/reverse
- GET /general-ledger
- GET /trial-balance
- GET /fiscal-periods
- POST /fiscal-periods/{id}/close

### Transactions & Reconciliation

- GET /transactions
- POST /transactions/imports
- GET /reconciliations
- POST /reconciliations/matches
- POST /reconciliations/{id}/confirm

### Reporting

- GET /reports/types
- POST /reports/generations
- GET /reports/generations/{id}
- GET /reports/{id}
- GET /reports/{id}/lineage
- POST /reports/{id}/confirm
- GET /reports/{id}/export

### Copilot

- POST /copilot/conversations
- GET /copilot/conversations
- GET /copilot/conversations/{id}
- POST /copilot/conversations/{id}/messages

### Integrations

- GET /integrations/catalog
- GET /integrations/connections
- POST /integrations/connections
- POST /integrations/{id}/sync
- GET /integrations/{id}/sync-jobs
- DELETE /integrations/connections/{id}

### Billing

- GET /billing/plans
- GET /billing/subscription
- GET /billing/usage
- GET /billing/history

Các API trên là danh sách contract mục tiêu. Cần chuẩn hóa request/response schemas trước khi các agent triển khai độc lập.

---

# PHẦN IX. LUỒNG NGHIỆP VỤ

## 36. Workflow 1 — First-time Setup

1. User registers.
2. User verifies email.
3. User logs in.
4. System detects onboarding incomplete.
5. Redirect to Business Setup.
6. User submits company information.
7. User configures accounting system.
8. User imports/confirms opening balances.
9. User selects automation mode.
10. User confirms settings.
11. Backend validates all required configurations.
12. Backend marks onboarding completed.
13. User enters Dashboard.

## 37. Workflow 2 — Full Automation

1. Document received.
2. AI extracts data.
3. Backend validates document.
4. AI generates accounting suggestion.
5. Accounting Engine validates suggestion.
6. Policy Engine checks eligibility.
7. If ELIGIBLE, the system requests posting.
8. Accounting Engine checks current mode and policy again.
9. Accounting Engine posts atomically.
10. Ledger is updated.
11. System creates audit log and notification.
12. Report data becomes available for refresh.

**Exception:** Nếu dữ liệu không đủ điều kiện, không tự ghi sổ. Chuyển sang Review Queue hoặc Blocked theo nguyên nhân.

## 38. Workflow 3 — Human-in-the-loop

1. Document received.
2. AI extracts data.
3. Backend validates document.
4. AI generates accounting suggestion.
5. Suggestion enters Review Queue.
6. User opens source document and suggestion.
7. User edits if needed.
8. User approves.
9. Accounting Engine validates again.
10. Accounting Engine posts journal entry.
11. Ledger and reports update.
12. Audit log records user approval.

## 39. Workflow 4 — Change Automation Mode

1. User opens Settings.
2. User selects Automation.
3. System displays current mode.
4. User selects another mode.
5. System displays effect and warnings.
6. User confirms.
7. Backend validates permission and onboarding.
8. Backend saves mode with version and audit log.
9. Active jobs recheck mode at the posting boundary.
10. Application displays updated mode.

## 40. Workflow 5 — Financial Report

1. User chooses report type.
2. User chooses period.
3. Backend reads posted accounting data.
4. Reporting Engine calculates values.
5. Validation rules check report consistency.
6. System generates draft snapshot.
7. User reviews.
8. User confirms report if complete.
9. User exports PDF/Excel.

---

# PHẦN X. NON-FUNCTIONAL REQUIREMENTS

## 41. Security

- HTTPS.
- Password hashing.
- Secure sessions.
- Authentication.
- Resource-level authorization.
- Business data isolation.
- Encrypted storage.
- Secure secret management.
- Rate limiting.
- Upload malware checks.
- API input validation.
- Audit logs.
- AI tool access restrictions.
- Prompt injection protection.
- Secure connector tokens.
- Backup encryption.
- Data retention policies.

## 42. Performance

Các mục tiêu kỹ thuật ban đầu:

- API thông thường p95 dưới 500 ms tại tải thiết kế, không tính AI và tác vụ dài.
- Large tables hỗ trợ pagination.
- AI jobs chạy bất đồng bộ.
- Báo cáo lớn chạy qua background jobs.
- Frontend hiển thị trạng thái processing.
- Dashboard có tối ưu truy vấn.

## 43. Reliability

- Atomic posting.
- Idempotent posting.
- Retry-safe jobs.
- Dead-letter/recovery mechanism.
- Error monitoring.
- Database backup.
- Restore testing.
- Ledger consistency checks.
- Không mất dữ liệu khi AI provider gặp lỗi.
- Không để một job lỗi làm thay đổi một phần số liệu kế toán.

## 44. Auditability

Các sự kiện cần ghi nhận:

- User login.
- Business configuration changes.
- Automation mode changes.
- Document edits.
- AI extraction runs.
- AI accounting suggestions.
- Policy decisions.
- User approvals.
- Auto-posting.
- Manual posting.
- Reversals.
- Period close.
- Report confirmations.
- Data export events khi phù hợp.

## 45. Data Privacy

- Không gửi dữ liệu ngoài phạm vi cần thiết đến AI provider.
- Không tiết lộ dữ liệu doanh nghiệp khác.
- Không đặt private documents tại public URLs.
- Signed URLs phải có thời hạn.
- Không lưu thông tin nhạy cảm trong ordinary application logs.
- Chính sách lưu giữ và xóa dữ liệu phải phân biệt dữ liệu thường với chứng từ/sổ kế toán có yêu cầu lưu trữ bắt buộc.

---

# PHẦN XI. ACCEPTANCE CRITERIA

## 46. Onboarding Tests

**AC-001:** Tài khoản mới đăng nhập sẽ vào onboarding, không vào Dashboard.

**AC-002:** Chưa hoàn tất Business Setup thì không thể hoàn tất onboarding.

**AC-003:** Người dùng phải chọn automation mode trước khi vào ứng dụng.

**AC-004:** Chế độ mặc định là HUMAN_IN_THE_LOOP.

**AC-005:** Khi chọn FULL_AUTO, người dùng phải xác nhận đã hiểu cơ chế ghi sổ tự động.

**AC-006:** Sau khi hoàn tất, hệ thống lưu thông tin cấu hình và chuyển đến Dashboard.

## 47. Full Automation Tests

**AC-007:** Một chứng từ hợp lệ và nghiệp vụ được policy cho phép có thể tạo bút toán POSTED mà không cần người dùng phê duyệt từng lần.

**AC-008:** Chứng từ thiếu trường bắt buộc không được auto-post.

**AC-009:** Bút toán không cân đối Nợ/Có bị từ chối.

**AC-010:** Nghiệp vụ bị xác định là trùng không được auto-post.

**AC-011:** Nếu kỳ kế toán đã khóa, auto-post phải thất bại an toàn.

**AC-012:** Auto-post phải lưu posting_method=AUTO và policy version.

**AC-013:** Khi policy trả REVIEW_REQUIRED, hệ thống tạo Review Queue item.

## 48. Human-in-the-loop Tests

**AC-014:** AI chỉ tạo đề xuất, không tự ghi sổ.

**AC-015:** Người dùng có thể xem và chỉnh sửa đề xuất.

**AC-016:** Chỉ sau khi người dùng phê duyệt và validation thành công, bút toán mới được POSTED.

**AC-017:** Đề xuất bị từ chối không được ghi sổ.

**AC-018:** Hệ thống lưu thông tin người phê duyệt.

## 49. Mode Switching Tests

**AC-019:** Chuyển FULL_AUTO sang HUMAN_IN_THE_LOOP khiến các yêu cầu auto-post mới không được tự commit.

**AC-020:** Chuyển sang FULL_AUTO không tự phê duyệt hàng loạt các đề xuất đang chờ.

**AC-021:** Bút toán đã posted không bị thay đổi khi chuyển mode.

**AC-022:** Lưu đầy đủ lịch sử thay đổi mode.

**AC-023:** Các job đang chạy phải kiểm tra lại policy trước khi ghi sổ.

## 50. Accounting Tests

**AC-024:** Debit = Credit là điều kiện bắt buộc.

**AC-025:** Retry request không tạo bút toán trùng.

**AC-026:** Journal entry đã POSTED không được sửa trực tiếp.

**AC-027:** Trial Balance phải nhất quán với journal entries đã posted và số dư mở sổ.

**AC-028:** Báo cáo tài chính chỉ sử dụng dữ liệu ghi sổ hợp lệ.

**AC-029:** Người dùng có thể truy vết từ chỉ tiêu báo cáo về journal entry và chứng từ.

---

# PHẦN XII. DEVELOPMENT ROADMAP

## 51. Phase 1 — Foundation & Onboarding (P0)

Backend:

- Auth.
- Business profile.
- Accounting configuration.
- Opening balances.
- Automation settings.
- Database migrations.

Frontend:

- Login/Register.
- Onboarding wizard.
- Automation mode selection.
- Dashboard layout.
- Settings.

**Deliverable:** Người dùng có thể tạo tài khoản, thiết lập công ty, lựa chọn chế độ và vào ứng dụng.

## 52. Phase 2 — AI Document Processing (P0)

Backend:

- Upload service.
- Object Storage.
- Background jobs.
- OCR/Vision extraction.
- Document validation.
- AI accounting suggestions.

Frontend:

- Documents list.
- Upload.
- Document detail.
- AI extraction review.
- Suggested entry viewer.

**Deliverable:** Upload chứng từ và nhận đề xuất hạch toán bằng AI.

## 53. Phase 3 — Accounting & Automation (P0)

Backend:

- Accounting Engine.
- Journal entries.
- Posting.
- Automation Policy Engine.
- Review Queue.
- General Ledger.
- Trial Balance.
- Audit logs.

Frontend:

- AI Suggestions.
- Review Queue.
- Journal Entries.
- General Ledger.
- Trial Balance.
- Automation History.

**Deliverable:** Cả Full Automation và Human-in-the-loop đều hoạt động thực tế.

## 54. Phase 4 — Financial Reporting (P0)

Backend:

- Report calculation.
- Report validation.
- Report snapshots.
- PDF/Excel export.

Frontend:

- Reporting Center.
- Report Preview.
- Drill-down.
- Export.

**Deliverable:** Tạo báo cáo kế toán/tài chính cơ bản từ sổ sách đã ghi nhận.

## 55. Phase 5 — Advanced Features (P1/P2)

- Bank reconciliation.
- Banking APIs.
- e-Invoice connectors.
- POS integrations.
- AI Copilot.
- Advanced financial reporting.
- Subscription/Billing.
- Advanced automation policies.
- Multi-business management.
- Accounting Firm Workspace nếu cần mở rộng.

---

# PHẦN XIII. DEFINITION OF DONE

Một tính năng được coi là hoàn thành khi:

1. Đúng nghiệp vụ đã đặc tả.
2. Backend có API contract.
3. Có database migrations.
4. Có input validation.
5. Có authentication/authorization.
6. Có unit/integration tests.
7. Có logging và error handling.
8. Frontend tích hợp API thật.
9. Có loading, empty, error states.
10. Không gây sai lệch dữ liệu kế toán.
11. Có audit log với thao tác quan trọng.
12. Có acceptance tests đạt yêu cầu.
13. Được kiểm tra với bộ dữ liệu kế toán chuẩn.

# PHẦN XIV. MVP COMPLETION CRITERIA

MVP hoàn thành khi người dùng có thể thực hiện toàn bộ luồng:

**Register → Configure Business → Set Opening Balances → Choose Automation Mode → Upload Invoice → AI Extraction → AI Accounting Suggestion → Auto-post or User Review → General Ledger → Trial Balance → Financial Report → Export.**

Hai chế độ phải hoạt động độc lập, đúng logic, và có thể chuyển đổi qua Settings.

**End of SRS v2.0**
