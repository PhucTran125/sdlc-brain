# Bảo mật

Tiêu chí tham chiếu: OWASP ASVS 5.0 mức L1 và OWASP Top 10 cho ứng dụng LLM (2025). Bảng dưới nêu **biện pháp đã cài và cách kiểm**, không phải chứng nhận tuân thủ; những chỗ chưa làm ghi rõ.

## ASVS L1 (phần liên quan)

| Nhóm | Biện pháp | Kiểm bằng |
|---|---|---|
| Xác thực | Mã nhân viên và mật khẩu, băm Argon2id (19 MiB, 2 vòng); sai mã hay sai mật khẩu trả lời như nhau, thời gian tính toán như nhau; mật khẩu tạm hết hạn sau 7 ngày và buộc đổi; tối thiểu 12 ký tự; chế độ `dev` chỉ để thử, và không chạy khi cơ sở dữ liệu đã có người dùng thật | `test_accounts.py`, `test_auth.py` |
| Phiên | Token ngẫu nhiên 256 bit, DB chỉ giữ SHA-256; cookie `HttpOnly`, `SameSite=Lax`, `Secure`; hết hạn 8 giờ; đăng xuất, khóa, đổi hay cấp lại mật khẩu thì mất hiệu lực ngay, kể cả luồng tiến độ đang mở | `test_auth.py`, `test_accounts_api.py`, `test_api_access.py` |
| Token Git của từng người | Mã hóa Fernet (khóa dẫn xuất HKDF từ `KB_SECRET_KEY`); chỉ ghi, không trả về, không vào log, nhật ký hay thông báo lỗi; chỉ chủ nhân dùng; khóa tài khoản hay cấp lại mật khẩu thì xóa; không theo chuyển hướng HTTP | `test_git_access.py` |
| Địa chỉ máy chủ Git | Chỉ quản trị hệ thống khai; bắt buộc `https` trừ máy cục bộ; không có API sửa địa chỉ | `test_git_access.py` |
| Phân quyền | Vai trò theo dự án, kiểm ở mọi API; người ngoài nhận 404 giống hệt dự án không tồn tại; test quét toàn bộ route và chạy từng vai trò trên từng API | `test_access.py`, `test_api_access.py`, `test_members_api.py` |
| Toàn vẹn khi duyệt | Chỉ BA, Tech lead, Dev leader merge được; gửi kèm mã commit guard đã kiểm, nội dung khác thì Git từ chối. Nhánh và commit được tạo một lần từ đúng bản gốc đã đọc, nên không ai chen nội dung vào trước được. Mục trùng mã với kho được cấp mã mới, không ghi đè | `test_merge.py`, `test_githost.py` |
| Giới hạn tần suất | Cửa sổ trượt: ghi theo IP; đăng nhập theo cặp mã và IP, theo mã, theo IP; lưu token Git và đổi mật khẩu theo tài khoản; trả 429 kèm `Retry-After` | `test_auth.py` |
| CSRF | Thao tác ghi kiểm `Origin` khớp `Host`/`X-Forwarded-Host` hoặc `KB_ALLOWED_ORIGINS` | `test_origin_check_blocks_cross_site_writes` |
| Kiểm tra đầu vào | Pydantic cho mọi body; upload kiểm kích thước, tên, **loại thật theo magic bytes**, đuôi khớp nội dung, UTF-8 | `test_ingest.py`, `test_api.py` |
| Upload | Zip bomb (số mục, tỉ lệ nén, dung lượng giải nén), path traversal, zip lạ; lưu theo sha256, không dùng tên người dùng làm đường dẫn | `test_ingest.py` |
| Xử lý lỗi | Lỗi RFC 9457, không lộ stack trace; lỗi 500 chỉ ghi vào log | `test_error_responses_match_the_spec` |
| Log | JSON, **không ghi nội dung tài liệu, trích dẫn, khóa**; che khóa `sk-`, `Bearer`, `glpat-` | `test_logging_worker.py` |
| Bí mật | Không có khóa AI hay token Git dùng chung trên máy chủ; `KB_SECRET_KEY` chỉ từ biến môi trường | `test_no_shared_ai.py`, `test_http_error_does_not_leak_token` |
| Header | `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, CSP chặt (bản production của web) | `next.config.ts`, middleware API, e2e chạy trên bản build |
| Phụ thuộc | pip-audit, npm audit, Bandit mỗi lần CI; Semgrep và gitleaks trong CI | `make security`, `.github/workflows/ci.yml` |
| Toàn vẹn | Nội dung ghi lên Git được so `content_sha` với bản guard đã kiểm; chỉ ghi dưới `kb/` | `test_githost.py` |

Chưa làm: HTTPS (do reverse proxy, mẫu Caddy), xác thực hai lớp, đối chiếu mật khẩu với danh sách mật khẩu đã lộ, xoay `KB_SECRET_KEY`, CSP không dùng `unsafe-inline` (Next.js cần nonce), quét virus cho file tải lên. Mở MR và merge mới test bằng GitLab, GitHub giả.

Rủi ro còn lại cần biết:

- Ai có cả cơ sở dữ liệu lẫn `KB_SECRET_KEY` thì dùng được token Git của mọi người. Token quyền `api` của GitLab với tới mọi dự án người đó vào được; nên dùng token giới hạn theo repo.
- Người có quyền merge trên Git vẫn merge thẳng ở đó được. Cách chặn ở mục Git của [ops.md](ops.md).
- Ai biết mã nhân viên của người khác có thể làm người đó phải chờ 15 phút bằng cách thử sai liên tục.

## OWASP LLM Top 10 (2025)

| Rủi ro | Biện pháp | Kiểm bằng |
|---|---|---|
| LLM01 Prompt injection | Tài liệu nằm trong khung `<tai_lieu>` được **vô hiệu hóa thẻ đóng**; prompt hệ thống coi nội dung là dữ liệu; guard máy P01 chặn chỉ thị nhúng trong đầu ra; kết quả LLM chỉ là dữ liệu có schema chặt, không điều khiển luồng | `test_security.py` |
| LLM02 Lộ thông tin nhạy cảm | Guard P02 chặn khóa, email, số điện thoại trong mục; máy chủ không gửi tài liệu cho AI nào; log không chứa nội dung | `test_guard_machine.py`, `test_llm.py` |
| LLM05 Xử lý đầu ra không an toàn | Đầu ra phải qua schema; id và verdict do code cấp, đầu ra của model không đặt được | `test_model_cannot_set_verdict_or_ids_through_output` |
| LLM06 Quyền hạn quá mức | LLM không có công cụ; không gọi Git, không ghi file | thiết kế |
| LLM09 Tin nhầm đầu ra | Mọi câu có trích dẫn nguyên văn do code kiểm; phát hiện LLM không xác minh được bị hạ cấp | `test_text_quote.py`, mutation test |
| LLM10 Tiêu thụ tài nguyên | Trần ngân sách theo lô, giới hạn kích thước/số file, vòng sửa tối đa 3 | `test_process.py` |

Giới hạn: kiểm thử chỉ chứng minh các lớp bảo vệ của code (khung dữ liệu, kiểm quote, guard máy). **Chưa đo** mức model thật chống lại prompt injection tinh vi; cần chạy bộ tấn công với model thật trước khi tin vào lớp LLM.
