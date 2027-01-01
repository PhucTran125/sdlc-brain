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
| `KB_GUARD_CONFIG` | config/guard.yaml | Ngưỡng của guard |
| `KB_DEMO_REPLAY` | trống | Đường dẫn file phản hồi ghi sẵn. Đặt thì web chuẩn hóa được nhưng kết quả là mẫu, và mọi trang có dải báo. Trống thì nút "Chuẩn hóa" bị khóa vì máy chủ không có AI |
| `KB_BUDGET_USD_PER_SUBMISSION` | 5 | Trần chi phí một lô; vượt thì lô báo lỗi "vượt ngân sách" |
| `KB_GUARD_NEEDS_QUALIFICATION` | true | Guard LLM chạy bóng (chỉ cảnh báo) cho tới khi model được thẩm định |
| `KB_AUTH_MODE` | dev | `dev` (không cần đăng nhập, ai vào được địa chỉ cũng có mọi quyền, chỉ để thử trên máy mình) hoặc `password` (mã nhân viên và mật khẩu). Ở `password`, thiếu `KB_SECRET_KEY` (>= 32 ký tự) thì api không khởi động |
| `KB_SECRET_KEY` | trống | Mã hóa token Git của từng người (Fernet, dẫn xuất HKDF). Đổi hoặc mất khóa này thì mọi người phải nhập lại token |
| `KB_COOKIE_SECURE` | true | Cờ `Secure` của cookie phiên; chỉ tắt khi thử qua http |
| `KB_RATE_LIMIT` | true | Giới hạn tần suất trong bộ nhớ từng tiến trình api |
| `KB_ALLOWED_ORIGINS` | [] | Origin được phép gọi API ghi, ngoài host hiện tại |
| `KB_OTLP_ENDPOINT` | trống | Điểm nhận OpenTelemetry (HTTP); trống thì span là no-op |

## Quan sát

Log là JSON một dòng ra stdout, **không ghi nội dung tài liệu, trích dẫn hay khóa** (có test). Mỗi job và mỗi yêu cầu có `request_id`/`job_id`. Mỗi lô ghi token, chi phí và thời gian theo vai trò và vòng ở bảng `run`; hiển thị trên trang lô. Span OpenTelemetry bao quanh mỗi job.

## Thẩm định model guard

1. `uv run kb eval` đo recall lỗi chặn và báo động giả trên bộ lỗi cài sẵn (`backend/src/sdlc_brain/evalset/defects.py`), báo cáo theo model ở `out/eval/`.
2. `uv run kb qualify` ghi kết quả vào `llm_qualification`; chỉ khi recall >= 90% và báo động giả <= 10% thì model được `enabled` và guard LLM mới chặn MR. Chưa thẩm định thì phát hiện LLM bị hạ thành cảnh báo.
3. Provider giả hoặc phát lại không bao giờ đạt `enabled`.

## AI

Máy chủ không giữ khóa AI nào và không có AI dùng chung (ADR-0020). Lệnh `kb run`, `kb eval`, `kb qualify` vẫn đọc `config/llm.yaml` và khóa từ biến môi trường của người chạy lệnh.

## Production

1. Đặt `KB_AUTH_MODE=password` và `KB_SECRET_KEY` (`openssl rand -hex 32`). Đổi `POSTGRES_PASSWORD`. Đặt `KB_DEMO_REPLAY=` (rỗng) để tắt demo, nếu không kết quả chuẩn hóa là mẫu ghi sẵn.
2. Chạy sau reverse proxy HTTPS (mẫu `deploy/Caddyfile.example`). Chỉ `127.0.0.1:3000` được mở ra proxy; cổng api 8000 đã chỉ bind localhost. Proxy phải tự đặt `X-Forwarded-For` và bỏ giá trị do trình duyệt gửi lên (Caddy làm sẵn), nếu không giới hạn theo địa chỉ mạng bị giả mạo được.
3. Migration chạy bằng service `migrate` trước api và worker (`alembic upgrade head`); nâng cấp: `docker compose up -d --build`.
4. Tạo quản trị đầu tiên, mật khẩu tạm chỉ hiện một lần:

   ```bash
   docker compose -f deploy/docker-compose.yml exec api kb create-admin 00123 --name "Họ tên"
   ```

   Khi đã có người đăng nhập thật thì chế độ `dev` không chạy trên cơ sở dữ liệu đó nữa, để quên biến môi trường cũng không mở toang ứng dụng.

   Lệnh này cũng dùng để cứu khi quản trị bị khóa hoặc quên mật khẩu: chạy lại với cùng mã, không cần `--name`.
5. Phiên đăng nhập 8 giờ, lưu trong DB. Khóa tài khoản, cấp lại hoặc đổi mật khẩu thì các phiên đó mất hiệu lực ở yêu cầu kế tiếp. Đăng xuất mọi người: `DELETE FROM auth_session`.
6. Giới hạn tần suất: ghi 240 lần mỗi phút theo IP. Đăng nhập trong 15 phút: 10 lần cho một mã từ một IP, 50 lần cho một mã từ mọi nơi, 300 lần cho một IP. Bộ đếm nằm trong bộ nhớ từng bản sao api; chạy nhiều bản sao thì giới hạn nhân lên.

### Git

- Quản trị hệ thống khai máy chủ Git ở trang Quản trị. GitLab: `https://<máy chủ>`. GitHub: `https://api.github.com`. Địa chỉ không sửa được sau khi lưu, vì sửa là gửi token của mọi người sang nơi khác.
- Quyền của token GitLab giới hạn theo repo (GitLab 19.2 trở lên): User đọc, Personal Access Token đọc (để hiện ngày hết hạn, không bắt buộc), Repository đọc, Branch đọc và tạo, Commit tạo, Merge Request đọc, tạo và merge. GitLab cũ hơn: token quyền `api`.
- Quyền của fine-grained token GitHub: Contents và Pull requests, đọc và ghi.
- **Chặn merge ngoài ứng dụng:** ứng dụng không ngăn được người có quyền merge thẳng trên Git. Trên GitLab, vào Settings, Repository, Protected branches của kho tri thức, đặt "Allowed to merge" chỉ gồm các BA, Tech lead và Dev leader, "Allowed to push" là No one.
- Người duyệt cần vừa có vai trò trong ứng dụng, vừa được merge vào nhánh gốc trên Git.

### Nâng cấp từ bản đăng nhập GitHub

1. Sao lưu DB. Bản này **xóa hẳn** cấu hình AI và khóa AI đã lưu trong ứng dụng.
2. Bỏ `KB_ADMINS`, `KB_ALLOWED_USERS`, `KB_SESSION_KEY`, `KB_OAUTH_*`, `KB_PUBLIC_URL`, `KB_GIT_TOKEN`, `KB_LLM_CONFIG`; đổi `KB_AUTH_MODE=oauth` thành `password`.
3. Giữ `KB_GIT_BASE_URL` và `KB_GIT_BASE_BRANCH` trong `deploy/.env` cho lần nâng cấp này, rồi chạy `docker compose up -d --build`. Dự án đang có kho được chuyển sang máy chủ Git tương ứng. Có dự án GitLab mà thiếu `KB_GIT_BASE_URL` thì bước `migrate` dừng lại và chưa đổi gì, để token nội bộ không bị gửi nhầm sang gitlab.com. Nâng cấp xong thì bỏ hai biến này.
4. Tạo quản trị đầu tiên, tạo tài khoản cho mọi người, thêm thành viên vào từng dự án cũ. Trước khi thêm, chỉ quản trị hệ thống thấy các dự án đó.
5. Nối dữ liệu cũ về tài khoản mới (chạy lại nhiều lần không sao): `kb link-user <tên GitHub cũ> <mã nhân viên>`.
6. Mỗi người nhập token Git ở trang Tài khoản của tôi. MR đã mở từ trước thì merge trên Git rồi bấm "Cập nhật trạng thái", hoặc bấm "Rút đề xuất" để mở lại.

## Sao lưu và dữ liệu

`scripts/backup.sh [thư mục]` lưu `pg_dump` (định dạng custom) và kho file thô vào một thư mục có `SHA256SUMS`; `scripts/restore.sh <thư mục>` kiểm checksum rồi khôi phục. Round-trip `pg_dump`/`pg_restore` đã thử trên DB cục bộ; hai script chưa chạy được với Docker trong môi trường phát triển. Hãy thử khôi phục trên máy trống trước khi tin vào bản sao lưu, và nhớ sao lưu cả `KB_SECRET_KEY`, ở nơi khác DB: ai có cả hai thì dùng được token Git của mọi người. Nguồn chân lý tri thức là kho Git.

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| Nút "Chuẩn hóa" bị khóa | Đúng như thiết kế khi không ở chế độ demo: máy chủ không có AI |
| 403 "Origin không hợp lệ" | Đặt `KB_ALLOWED_ORIGINS` cho domain mà trình duyệt dùng |
| Lô "Lỗi: lỗi khi xử lý (..., job #N)" | Job đã hết lượt thử (`dead`). Xem `job.last_error` và log `worker`, sửa rồi "Chạy lại" |
| Trang lô báo "Chưa mở được MR" | Lý do nằm ngay trong thông báo: token thiếu quyền, kho hoặc nhánh gốc sai, Git không trả lời. Sửa rồi bấm lại |
| Không đổi được kho của dự án | Còn lô có MR ở kho cũ. Vào từng lô để merge hoặc bấm "Rút đề xuất" |
| Không merge được dù có vai trò duyệt | Tài khoản Git của người đó chưa được merge vào nhánh gốc, hoặc nội dung trên Git đã khác bản đã kiểm |
| Quản trị hệ thống không vào được | `kb create-admin <mã>` trên máy chủ |
| "Quá nhiều yêu cầu" khi đăng nhập | Chờ hết 15 phút, hoặc khởi động lại api để xóa bộ đếm |
