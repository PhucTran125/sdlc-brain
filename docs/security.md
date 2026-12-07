# Bảo mật

Tiêu chí tham chiếu: OWASP ASVS 5.0 mức L1 và OWASP Top 10 cho ứng dụng LLM (2025). Bảng dưới nêu **biện pháp đã cài và cách kiểm**, không phải chứng nhận tuân thủ; những chỗ chưa làm ghi rõ.

## ASVS L1 (phần liên quan)

| Nhóm | Biện pháp | Kiểm bằng |
|---|---|---|
| Xác thực, phiên | GitHub OAuth với `state` chống CSRF; cookie phiên ký HMAC-SHA256, `HttpOnly`, `SameSite=Lax`, `Secure`, hết hạn 8 giờ; danh sách người được phép, thiếu cấu hình thì không khởi động; chế độ `dev` chỉ để thử | `test_auth_prod.py`, `test_api.py` |
| Khóa API trong DB | Mã hóa Fernet (khóa dẫn xuất HKDF từ `KB_SECRET_KEY`); chỉ ghi, không trả về, không vào log hay audit; lỗi kiểm tra kết nối che khóa | `test_llm_settings.py` |
| Phân quyền | Chỉ admin (`KB_ADMINS`) đổi cấu hình AI, chạy kiểm tra kết nối và thẩm định | `test_only_admins_can_change_in_oauth_mode` |
| Giới hạn tần suất | Cửa sổ trượt theo IP: ghi, kiểm tra kết nối, thẩm định, đăng nhập; trả 429 kèm `Retry-After` | `test_rate_limit_*` |
| CSRF | Thao tác ghi kiểm `Origin` khớp `Host`/`X-Forwarded-Host` hoặc `KB_ALLOWED_ORIGINS` | `test_origin_check_blocks_cross_site_writes` |
| Kiểm tra đầu vào | Pydantic cho mọi body; upload kiểm kích thước, tên, **loại thật theo magic bytes**, đuôi khớp nội dung, UTF-8 | `test_ingest.py`, `test_api.py` |
| Upload | Zip bomb (số mục, tỉ lệ nén, dung lượng giải nén), path traversal, zip lạ; lưu theo sha256, không dùng tên người dùng làm đường dẫn | `test_ingest.py` |
| Xử lý lỗi | Lỗi RFC 9457, không lộ stack trace; lỗi 500 chỉ ghi vào log | `test_error_responses_match_the_spec` |
| Log | JSON, **không ghi nội dung tài liệu, trích dẫn, khóa**; che khóa `sk-`, `Bearer`, `glpat-` | `test_logging_worker.py` |
| Bí mật | Khóa API và token Git chỉ từ biến môi trường; token không xuất hiện trong thông báo lỗi Git host | `test_http_error_does_not_leak_token` |
| Header | `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, CSP chặt (bản production của web) | `next.config.ts`, middleware API, e2e chạy trên bản build |
| Phụ thuộc | pip-audit, npm audit, Bandit mỗi lần CI; Semgrep và gitleaks trong CI | `make security`, `.github/workflows/ci.yml` |
| Toàn vẹn | Nội dung ghi lên Git được so `content_sha` với bản guard đã kiểm; chỉ ghi dưới `kb/` | `test_githost.py` |

Chưa làm: HTTPS (do reverse proxy, mẫu Caddy), đăng nhập GitLab, thu hồi từng phiên, phân quyền theo dự án (mọi người dùng được phép thấy mọi dự án), CSP không dùng `unsafe-inline` (Next.js cần nonce), quét virus cho file tải lên, luồng OAuth chưa thử với GitHub thật (mới test bằng server giả).

## OWASP LLM Top 10 (2025)

| Rủi ro | Biện pháp | Kiểm bằng |
|---|---|---|
| LLM01 Prompt injection | Tài liệu nằm trong khung `<tai_lieu>` được **vô hiệu hóa thẻ đóng**; prompt hệ thống coi nội dung là dữ liệu; guard máy P01 chặn chỉ thị nhúng trong đầu ra; kết quả LLM chỉ là dữ liệu có schema chặt, không điều khiển luồng | `test_security.py` |
| LLM02 Lộ thông tin nhạy cảm | Guard P02 chặn khóa, email, số điện thoại trong mục; `local_only` cấm profile gửi dữ liệu ra ngoài; log không chứa nội dung | `test_guard_machine.py`, `test_llm.py` |
| LLM05 Xử lý đầu ra không an toàn | Đầu ra phải qua schema; id và verdict do code cấp, đầu ra của model không đặt được | `test_model_cannot_set_verdict_or_ids_through_output` |
| LLM06 Quyền hạn quá mức | LLM không có công cụ; không gọi Git, không ghi file | thiết kế |
| LLM09 Tin nhầm đầu ra | Mọi câu có trích dẫn nguyên văn do code kiểm; phát hiện LLM không xác minh được bị hạ cấp | `test_text_quote.py`, mutation test |
| LLM10 Tiêu thụ tài nguyên | Trần ngân sách theo lô, giới hạn kích thước/số file, vòng sửa tối đa 3 | `test_process.py` |

Giới hạn: kiểm thử chỉ chứng minh các lớp bảo vệ của code (khung dữ liệu, kiểm quote, guard máy). **Chưa đo** mức model thật chống lại prompt injection tinh vi; cần chạy bộ tấn công với model thật trước khi tin vào lớp LLM.
