# Quyết định, gates và rủi ro

## Validation log
17/10/2026: user xác nhận **chưa chốt chế độ kế toán và bộ mẫu báo cáo đầu tiên**. Đây là quyết định user, không phải lựa chọn ngầm của planner. G1 là điều kiện trước triển khai accounting rules/report templates; auth/business/contract foundation không bị chặn. Chưa có quyết định user cho các gates khác. Không tuyên bố tuân thủ pháp lý khi chưa xác nhận chế độ/mẫu/rules áp dụng.

## Gates trước implementation/release
| Gate | Chưa rõ / quyết định cần có | Owner đề xuất | Chặn | Acceptance để đóng |
|---|---|---|---|---|
| G1 | Regime, chart và các mẫu báo cáo P0, nghiệp vụ hỗ trợ | Product + accountant | P03 chart/rules, P06 hạch toán, P08 templates, release | Danh sách supported được ký nhận; version rules/templates; golden dataset và expected totals/lineage; không mặc định tất cả mẫu SRS §19 |
| G2 | Base currency, scale/rounding, ngày mở sổ, fiscal years/periods, corrections, FX scope | Accountant + backend lead | P03/04 money/calendar invariants | Ví dụ rounding/precision/period boundaries có expected results; base currency-only trước FX, reject unsupported foreign entries, không silently convert |
| G3 | Session transport, FE origin; mail, object storage, scanner, OCR/LLM provider/capability, worker vận hành | Backend + security + operations | P02 bearer/mail/MFA; P05 storage; P06 provider; release | User chọn JWT Bearer access + refresh token rotation (2026-10-18). Access token ký bất đối xứng, sống ngắn; refresh token opaque ngẫu nhiên, chỉ lưu hash, xoay một lần mỗi lần dùng và thu hồi cả token family khi phát hiện replay. Chốt origin/secret management; provider gates khác vẫn mở; sandbox test; không mặc định provider hiện có đủ XML/PDF/structured JSON |
| G4 | Allowed auto types, maximum amounts, validation/review conditions, policy version/effective date | Product + accountant | Enable FULL_AUTO P07 | Policy fixtures eligible/review/blocked và thresholds được duyệt; consent+MFA; chưa có thì auto disabled, không bịa mức tiền |
| G5 | Retention từng loại dữ liệu, deletion/archive, residency, backup RPO/RTO | Product + operations + accountant | Storage cleanup và release DR | Retention phân biệt log thường với chứng từ/ledger; encrypted backup/restore drill có số đo so target; credentials rotation/runbook |
| G6 | FE repository tuyệt đối, owner, stack, deploy origin và API client CI | Product + FE lead | FE implementation P09/product MVP | Có FE_ROOT, absolute affected files, API thật, E2E hai mode; chưa chọn thì không ghi FE vào backend tùy tiện |
| G7 | Tải thiết kế, dataset size, concurrency, target job throughput và resource budget | Product + operations + QA | Performance signoff P10 | Workload agreed, ordinary API p95<500ms tại workload đó; async jobs/reports đo riêng; resource/cost limits |

## Quyết định kỹ thuật đề xuất (chưa là kết quả triển khai)
- Giữ stack và Clean Architecture đang có, module Python trong từng layer; domain framework-free, application ports; không dựng lại framework.
- V1 production tắt v0 business routes hoặc demo deploy+DB riêng. Legacy rows không có business được giữ riêng unassigned; chỉ migrate khi có mapping được xác nhận, không tự giao cho tài khoản đầu tiên.
- Nonzero opening có một opening journal duy nhất cho business/opening scope; opening_balances chỉ provenance. Zero dùng explicit immutable confirmation receipt không monetary journal. Sửa số dư sau confirm bằng correction journal, không đổi dữ liệu gốc, không cộng hai nguồn trong TB.
- Ledger phân kỳ theo accounting_date/effective_date và fiscal_period; posted_at chỉ audit/cutoff. Gồm original dù lifecycle REVERSED và reversal; lifecycle suy từ append-only link, không sửa original. Opening không tính vào turnover. Không dùng balance cache làm nguồn chân lý.
- Shared lock thứ tự business automation/config gate→period→semantic source→suggestion/review/journal; mọi writer mode/pause/settings/config/close/post phải dùng protocol. Multi-row sort UUID; short transactions, no paid provider I/O trong locks.
- Idempotency receipt business+operation+key/hash và unique semantic source+operation+allocation chống khác key cùng nghiệp vụ. Một document có thể chứa nhiều nghiệp vụ hợp lệ nên không unique document tuyệt đối. Hash gồm canonical request/revisions, không chỉ amount.
- DB guards append-only posted header/lines/audit/confirmed report values; runtime role không disable guard. Dữ liệu chưa posted có expected_version; approvals/decisions bind source+suggestion+config versions; stale→409/review, không auto reuse approval.
- Transactional outbox cùng mutation; consumer dedupe. PG persistent worker ưu tiên ít thành phần, Celery/Redis là lựa chọn đánh giá sau workload. Paid AI ambiguous attempt không tự retry vô hạn hoặc hứa exactly once; usage unknown được giữ unknown.
- Report snapshot input consistent/cutoff và versioned config/template/rules; line contribution lineage persisted; confirmed snapshot/export bất biến, post sau tạo draft mới. LLM không tính chỉ tiêu chính thức.

## Risk register
| Rủi ro | Mức | Biện pháp / evidence bắt buộc |
|---|---|---|
| Mode/pause/close đổi sau check gây auto commit sai | Critical | Shared PG gate/period lock và recheck; deterministic barrier races P04/P07 |
| Hai keys/source revisions sinh hai posted journals | Critical | Unique semantic identity + payload digest + stale approval binding, PG contention tests |
| Original reversal bị bỏ khỏi ledger/opening double-count | Critical | Golden fixture mở sổ+original+reversal; phân kỳ accounting_date, additive lineage sums và formula reconstruction |
| Ownership bypass qua v0, object URL, nested FK/job/export | Critical | Tắt/tách demo, business composite FK/scoped repositories, 2-business negative matrix |
| AI hallucination/prompt injection/provider lỗi/tốn phí retry | High | Schema+deterministic rules, no ledger tools, provenance, budget/attempt uncertainty/recovery |
| Mutation ledger/audit/snapshot qua direct SQL hoặc cascade | Critical | DB guards/privileges bao phủ parent+child+delete cascades, raw SQL tests; DBA access là đặc quyền vận hành phải audit |
| Template regime không đủ dữ liệu để báo cáo | High | G1 supported catalog, accountant golden data, warning/block confirmation; advanced backlog explicit |
| Restore không phục hồi đủ DB/files/lineage | High | G5 measured restore drill, encrypted backup + integrity reconciliation |
| Backend xong nhưng FE mock/chưa có | High | G6/P09 release gate, E2E API thật, không claim product done |
| Ước lượng vượt do providers/phạm vi accounting | High | Khoảng effort, chưa gồm chờ gates/P1/P2; re-estimate sau G1–G7; phase delivery theo evidence |

## Cách xử lý quyết định chưa chốt
Không dừng lập kế hoạch; ghi gate và tiếp tục phần độc lập. Khi cook bắt đầu, làm concrete contracts/options/fixtures để người phụ trách duyệt quyết định ảnh hưởng. Chưa chốt gate thì không expose capability tương ứng hoặc đánh dấu nghiệm thu đạt.
