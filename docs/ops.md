# Vận hành

## Dịch vụ

`db` (PostgreSQL), `migrate` (chạy một lần), `api` (FastAPI, cổng 8000), `worker` (nhận job từ bảng `job`), `web` (Next.js, cổng 3000, chuyển `/api/*` sang `api`).

- Sống: `GET /healthz`. Sẵn sàng (kiểm DB): `GET /readyz`.
- Đặc tả: `GET /openapi.json` (OpenAPI 3.1); bản chốt ở `docs/openapi.json`. Lỗi theo RFC 9457 (`application/problem+json`).
- Có thể chạy nhiều `worker`; hàng đợi dùng `SKIP LOCKED`, job treo quá `KB_JOB_VISIBILITY_SECONDS` được nhận lại.

## Cấu hình (biến môi trường, tiền tố `KB_`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `KB_DATABASE_URL` | postgresql+psycopg://sdlc:sdlc@localhost:5432/sdlc | Kết nối DB |
| `KB_RAW_STORE_DIR` | data/raw | Kho file thô (đặt volume bền) |
| `KB_LLM_CONFIG`, `KB_GUARD_CONFIG` | config/llm.yaml, config/guard.yaml | Profile/vai trò LLM; ngưỡng guard |
| `KB_DEMO_REPLAY` | trống | Đường dẫn file phản hồi ghi sẵn; đặt thì không gọi LLM thật |
| `KB_BUDGET_USD_PER_SUBMISSION` | 5 | Trần chi phí một lô; vượt thì lô báo lỗi "vượt ngân sách" |
| `KB_GUARD_NEEDS_QUALIFICATION` | true | Guard LLM chạy bóng (chỉ cảnh báo) cho tới khi model được thẩm định |
| `KB_AUTH_MODE` | dev | `dev` (một người dùng) hoặc `oauth` (cần `KB_SESSION_KEY` >= 32 ký tự) |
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

## Sao lưu và dữ liệu

Cần sao lưu volume DB và kho file thô. Nguồn chân lý tri thức là kho Git. Dự án đặt `local_only` chỉ dùng profile có `data_leaves_premises: false`.

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| Lô "Lỗi: lỗi LLM" | Khóa sai, model từ chối hoặc hết hạn mức; xem log `worker`, sửa rồi "Chạy lại" |
| Lô "Lỗi: vượt ngân sách" | Tăng `KB_BUDGET_USD_PER_SUBMISSION` hoặc giảm số file |
| 403 "Origin không hợp lệ" | Đặt `KB_ALLOWED_ORIGINS` cho domain mà trình duyệt dùng |
| Job `dead` | Xem `job.last_error`; tạo lại bằng nút "Chạy lại" |
