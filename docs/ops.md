# Vận hành

## Dịch vụ

`db` (PostgreSQL), `migrate` (chạy một lần), `api` (FastAPI, cổng 8000), `worker` (nhận job từ bảng `job`), `web` (Next.js, cổng 3000, chuyển `/api/*` sang `api`).

- Sống: `GET /healthz`. Sẵn sàng (kiểm DB): `GET /readyz`.
- Đặc tả: `GET /openapi.json` (OpenAPI 3.1); bản chốt ở `docs/openapi.json`. Lỗi theo RFC 9457 (`application/problem+json`).
- Có thể chạy nhiều `worker`; hàng đợi dùng `SKIP LOCKED`, worker gia hạn job đang chạy mỗi 1/3 `KB_JOB_VISIBILITY_SECONDS`, nên chỉ job của worker đã chết mới được nhận lại. Worker mất quyền giữ job thì kết quả của nó bị bỏ.

## Cấu hình (biến môi trường, tiền tố `KB_`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `KB_DATABASE_URL` | postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc | Kết nối DB |
| `KB_RAW_STORE_DIR` | data/raw | Kho file thô (đặt volume bền) |
| `KB_LLM_CONFIG`, `KB_GUARD_CONFIG` | config/llm.yaml, config/guard.yaml | Profile/vai trò LLM; ngưỡng guard |
| `KB_DEMO_REPLAY` | trống | Đường dẫn file phản hồi ghi sẵn; đặt thì không gọi LLM thật |
| `KB_BUDGET_USD_PER_SUBMISSION` | 5 | Trần chi phí một lô; vượt thì lô báo lỗi "vượt ngân sách" |
| `KB_GUARD_NEEDS_QUALIFICATION` | true | Guard LLM chạy bóng (chỉ cảnh báo) cho tới khi model được thẩm định |
| `KB_AUTH_MODE` | dev | `dev` (một người dùng, chỉ để thử) hoặc `oauth` (GitHub). Ở `oauth`, thiếu `KB_SESSION_KEY`, `KB_SECRET_KEY` (>= 32 ký tự), `KB_OAUTH_CLIENT_ID/SECRET`, `KB_PUBLIC_URL`, hoặc cả `KB_ADMINS` lẫn `KB_ALLOWED_USERS` thì api không khởi động |
| `KB_ADMINS`, `KB_ALLOWED_USERS` | trống | Tên GitHub, phân cách bằng dấu phẩy hoặc JSON. Admin được đổi cấu hình AI; người trong `KB_ALLOWED_USERS` chỉ dùng ứng dụng |
| `KB_SECRET_KEY` | trống | Mã hóa khóa API lưu trong DB (Fernet, dẫn xuất HKDF). Đổi hoặc mất khóa này thì các khóa đã lưu không giải mã được, phải nhập lại |
| `KB_COOKIE_SECURE` | true | Cờ `Secure` của cookie phiên; chỉ tắt khi thử qua http |
| `KB_RATE_LIMIT` | true | Giới hạn tần suất trong bộ nhớ từng tiến trình api |
| `KB_ALLOWED_ORIGINS` | [] | Origin được phép gọi API ghi, ngoài host hiện tại |
| `KB_GIT_*` | | Git host; token đọc từ biến tên trong `KB_GIT_CREDENTIAL_ENV` (mặc định `KB_GIT_TOKEN`) |
| `KB_OTLP_ENDPOINT` | trống | Điểm nhận OpenTelemetry (HTTP); trống thì span là no-op |
| `ANTHROPIC_API_KEY` | | Khóa model thật; chỉ qua biến môi trường |

## Quan sát

Log là JSON một dòng ra stdout, **không ghi nội dung tài liệu, trích dẫn hay khóa** (có test). Mỗi job và mỗi yêu cầu có `request_id`/`job_id`. Mỗi lô ghi token, chi phí và thời gian theo vai trò và vòng ở bảng `run`; hiển thị trên trang lô. Span OpenTelemetry bao quanh mỗi job.

## Thẩm định model guard

1. `uv run kb eval` đo recall lỗi chặn và báo động giả trên bộ lỗi cài sẵn (`backend/src/sdlc_brain/evalset/defects.py`), báo cáo theo model ở `out/eval/`.
2. `uv run kb qualify` ghi kết quả vào `llm_qualification`; chỉ khi recall >= 90% và báo động giả <= 10% thì model được `enabled` và guard LLM mới chặn MR. Chưa thẩm định thì phát hiện LLM bị hạ thành cảnh báo.
3. Provider giả hoặc phát lại không bao giờ đạt `enabled`.

## Cấu hình AI trong ứng dụng

Trang **Cài đặt AI** (admin) lưu profile, khóa và vai trò vào DB; worker đọc lại cấu hình ở mỗi job nên đổi xong có hiệu lực ngay, không cần khởi động lại. Khi DB chưa có profile, ứng dụng dùng `config/llm.yaml` và trang cho nút nhập vào DB. Khóa API nhập trên web được mã hóa bằng `KB_SECRET_KEY`, không bao giờ trả về trình duyệt, không vào log và không vào audit; có thể thay bằng tên biến môi trường (`api_key_env`) nếu muốn khóa nằm ở máy chủ. Nút "Kiểm tra kết nối" gọi model một lần (và thử đầu ra có cấu trúc); "Chạy thẩm định" xếp job `qualify` cho worker.

## Production

1. Đặt `KB_AUTH_MODE=oauth` và các biến ở bảng trên. Tạo GitHub OAuth App với callback `<KB_PUBLIC_URL>/api/auth/callback`.
2. Chạy sau reverse proxy HTTPS (mẫu `deploy/Caddyfile.example`). Chỉ `127.0.0.1:3000` được mở ra proxy; cổng api 8000 đã chỉ bind localhost.
3. Đổi `POSTGRES_PASSWORD`, không dùng mặc định.
4. Migration chạy bằng service `migrate` trước api và worker (`alembic upgrade head`); nâng cấp: `docker compose up -d --build`.
5. Giới hạn tần suất: ghi 240/phút, kiểm tra kết nối 10/phút, thẩm định 3/giờ, đăng nhập 20/phút, theo IP (hop cuối của `X-Forwarded-For`). Bộ đếm nằm trong bộ nhớ từng bản sao api; chạy nhiều bản sao thì giới hạn nhân lên, cần giới hạn ở proxy.
6. Phiên đăng nhập 8 giờ, ký HMAC, **chưa có thu hồi từng phiên**: muốn đăng xuất mọi người thì đổi `KB_SESSION_KEY`.

## Sao lưu và dữ liệu

`scripts/backup.sh [thư mục]` lưu `pg_dump` (định dạng custom) và kho file thô vào một thư mục có `SHA256SUMS`; `scripts/restore.sh <thư mục>` kiểm checksum rồi khôi phục. Round-trip `pg_dump`/`pg_restore` đã thử trên DB cục bộ; hai script chưa chạy được với Docker trong môi trường phát triển. Hãy thử khôi phục trên máy trống trước khi tin vào bản sao lưu, và nhớ sao lưu cả `KB_SECRET_KEY` (ở nơi khác DB). Nguồn chân lý tri thức là kho Git. Dự án đặt `local_only` chỉ dùng profile có `data_leaves_premises: false`.

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| Lô "Lỗi: lỗi LLM" | Khóa sai, model từ chối hoặc hết hạn mức; xem log `worker`, sửa rồi "Chạy lại" |
| Lô "Lỗi: vượt ngân sách" | Tăng `KB_BUDGET_USD_PER_SUBMISSION` hoặc giảm số file |
| 403 "Origin không hợp lệ" | Đặt `KB_ALLOWED_ORIGINS` cho domain mà trình duyệt dùng |
| Lô "Lỗi: cấu hình AI chưa dùng được" | Thiếu vai trò extractor, thiếu khóa hoặc sai `KB_SECRET_KEY`; sửa ở Cài đặt AI rồi "Chạy lại" |
| Lô "Lỗi: lỗi khi xử lý (..., job #N)" | Job đã hết lượt thử (`dead`). Xem `job.last_error` và log `worker`, sửa rồi "Chạy lại" |
| Bấm mở MR mà không có MR | Job `mr` lỗi chưa hiện trên giao diện; xem `job.last_error` |
