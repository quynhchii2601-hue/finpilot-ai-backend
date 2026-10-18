# API v1 contract baseline

Status: P02 auth/business APIs and encrypted email outbox/Resend worker are implemented. P03 onboarding, accounting configuration and opening-balance draft APIs are implemented. P04 journal/posting/GL/TB and opening-balance confirmation foundations are implemented; P04 remains in progress, and posting is blocked until G1/G2 catalogs and accounting decisions are approved. P05 document upload, private object storage, file/version/checksum records and durable preparation jobs are implemented; PostgreSQL/MinIO acceptance is pending. AI extraction/suggestions (P06), automation policy/review workflows (P07), and reports (P08) are not implemented. `/api/v0` remains local/test only; production disables v0 business/AI routes and `/docs` plus `/openapi.json`.
Opening-balance confirmation/posting APIs exist, but posting requires approved accounting configuration/catalogs and a valid open fiscal period.

## Quy ước chung

- Base path `/api/v1`; JSON UTF-8 cho API nghiệp vụ. Endpoint export trả binary với content type và file name rõ; không trả URL public cho chứng từ.
- V1 business routes yêu cầu session principal và business access được server xác thực. Không tin `business_id` trong body/query. Mọi resource lồng nhau, job, export, cache và file đều phải có business scope.
- Request/response dùng Pydantic theo API version. Handler chỉ validate, gọi application use case, ánh xạ kết quả; accounting rules ở domain/application.
- Tiền gửi/trả là decimal string, ví dụ `"150000.0000"`; từ chối JSON float. Datetime bắt buộc timezone-aware ISO 8601. `accounting_date` tách biệt `posted_at`.
- List có stable sort và bounded pagination (mặc định limit 20, tối đa 100); không trả collection vô hạn.
- Trả `X-Request-ID`. Error envelope ổn định:

```json
{"error":{"code":"validation_error","message":"Request validation failed.","request_id":"..."}}
```

Không echo dữ liệu tài chính, password, token, prompt, ảnh, signed URL hoặc vendor body trong lỗi/log thông thường. Status: 400 malformed, 401 unauthenticated, 403 forbidden, 404 missing hoặc ngoài business, 409 stale/idempotency/state conflict, 422 validation/domain, 429 rate limit, 5xx dependency lỗi đã sanitize.

- Mutation có side effect nhận `Idempotency-Key` và persist canonical payload digest theo business+operation. Cùng key/cùng digest replay response; cùng key khác digest trả 409. `202 Accepted` chỉ cho durable job đã được persist, trả resource/location để đọc trạng thái; FastAPI in-process background tasks không đủ bền vững.
- Draft update dùng version ETag/`expected_version`; stale edit/approval trả 409. Approve/post kiểm tra lại source, suggestion, policy và period ngay tại commit boundary.
- Authenticated v1 requests use `Authorization: Bearer <access_token>`; clients keep the short-lived access token in memory. Browser refresh/logout use an HttpOnly, Secure, SameSite=Strict refresh cookie in production plus signed double-submit `csrf_token` cookie and `X-CSRF-Token` header. JWT access tokens use RS256, `kid`, issuer/audience validation and a configured verification key ring. Opaque refresh tokens are rotated and stored only as hashes; replay revokes the family. CORS origins are explicit environment allowlists. Rotation runbook: add new private/public pair and `JWT_KEY_ID`; include the previous public key in `JWT_VERIFICATION_KEYS`; deploy all verifiers with both; begin signing with the new key; retain the previous public key for at least the maximum access-token lifetime plus clock-skew allowance; then remove it. Emergency key revocation removes its `kid` from the verification ring, immediately invalidating access tokens signed with it; users can obtain new access tokens by refreshing a still-valid server-side session.
- V0 là shared demo key, không xác thực user hay tenant. Chỉ mount trong local/test. Production không mount API business/AI v0 để tránh đường vượt tenant khi cùng database. Transaction demo cũ tiếp tục unassigned và không được v1 truy cập hoặc tự chuyển thành business/account/journal.

## API mục tiêu

Toàn bộ 76 method/path yêu cầu tại SRS §35 được phân owner P0 hoặc backlog và ghi trong bảng [requirements traceability](../plans/20261017-srs-v2-implementation/requirements-traceability.md#api-inventory-35-base-apiv1). Supplementary API dưới đây cũng được đánh dấu owner/schema trước triển khai.

| Surface | Method/path bổ sung | Phase | Contract detail |
|---|---|---|---|
| Email verification | POST `/auth/verify-email`, POST `/auth/resend-verification` | P01/P02 | Token một lần đã hash, có hạn; không lộ account enumeration. |
| Password reset | POST `/auth/reset-password` | P01/P02 | Token một lần đã hash; revoke sessions sau đổi mật khẩu. |
| MFA | `/auth/mfa/*` | P01/P02 | Enrollment, challenge, recovery codes; step-up trước bật auto-post. |
| User profile | GET/PATCH `/users/me` | P01/P02 | Email/security change yêu cầu verification hoặc step-up. |
| Document management (implemented P05) | POST `/documents/uploads`, POST `/documents/uploads/{upload_id}/complete`, GET `/documents`, GET `/documents/{document_id}`, GET `/documents/{document_id}/download` | P05 | Business-scoped; private storage; download returns a short-lived signed URL bound to the stored object version. `?inline=true` supports PDF/JPEG/PNG preview. PostgreSQL/MinIO acceptance remains pending. |
| Document preparation jobs (implemented P05) | POST `/documents/{document_id}/process`, GET `/documents/{document_id}/jobs`, POST `/document-jobs/{job_id}/retry` | P05 | Enqueues/retries durable `DOCUMENT_PREPARATION` jobs; Owner/Chief Accountant manage processing and retry. Worker verifies the immutable file and reports `ready_for_p06`; it does not perform AI extraction. |
| Dashboard | GET `/dashboard?period=...` | P01/P08 | Số liệu chính thức chỉ đọc từ posted ledger, phân biệt dự kiến. |
| Notifications | GET `/notifications`, GET `/notifications/{id}`, PATCH `/notifications/{id}` | P01/P08 | Scope theo business; read mutation idempotent. |
| Generic job status/retry | GET `/jobs/{id}`, restricted POST retry | P01/future | Generic job endpoints are not implemented; P05 document-job status/retry routes are listed above. |
| Business membership | PATCH `/businesses/current`, GET `/businesses/current/members`, POST `/businesses/current/member-invitations`, DELETE `/business-invitations/{invitation_id}`, PATCH/DELETE `/businesses/current/members/{user_id}`, POST `/business-invitations/accept` | P02 | Business profile and member administration are Business Owner only; each membership has one role; changes/revocations are audited; invitations bind to this business, are single-use/expiring, and require an authenticated verified matching email to accept. |
| Onboarding draft | GET `/onboarding/status`, PUT `/onboarding/draft` | P02/P03 | Business-scoped, role-checked and resumable; draft data rejects secret-like fields. Draft persistence does not mean accounting configuration or opening balances are approved. |
| Automation mode | GET/PUT `/automation/settings` | P03/P07 | HUMAN_IN_THE_LOOP default. FULL_AUTO selection requires Owner consent and recent MFA; it remains pending capability and `auto_post_enabled=false` until policy/posting support is implemented. |

Routes còn lại thuộc B01–B11 được liệt kê §35; không được hiển thị như khả dụng trước backend và acceptance tương ứng.

## Migration và tương thích

P01 chưa đổi schema transactions. Migration sau dùng Alembic revisions mới, không sửa revision 0001. Legacy demo rows không có `business_id` ở trạng thái unassigned và bị loại khỏi truy vấn v1. Chỉ migrate khi có owner mapping được duyệt, dry-run counts, recovery plan và reconciliation acceptance. Nếu không có mapping, tiếp tục cô lập; không gán cho tài khoản đầu tiên.

Schema OpenAPI thực của từng phase được snapshot test sau khi implement; P09 sinh client từ OpenAPI thực khi P0 contracts ổn định và G6 chốt FE repository/origin. Các path được inventory nhưng chưa implement không xuất hiện như active operations trong app OpenAPI.

