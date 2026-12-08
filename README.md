# sdlc-brain

Ứng dụng web cho BA: đẩy tài liệu thô, nhận lại các mục tri thức đúng template (TERM, ACT, PROC, ENT, RULE, FEAT+AC, TC, Q). Mỗi câu có đoạn nguồn và trích dẫn nguyên văn do **code** kiểm, qua guard hai lớp (máy, rồi LLM), tối đa 3 vòng sửa, rồi mở MR/PR vào kho tri thức Git để BA duyệt.

Kế hoạch: [docs/phase1-plan.md](docs/phase1-plan.md). Kiến trúc (C4 mức 1–3): [docs/architecture.md](docs/architecture.md). Quyết định kiến trúc: [docs/adr/](docs/adr/). Hướng dẫn BA: [docs/ba-guide.md](docs/ba-guide.md). Vận hành: [docs/ops.md](docs/ops.md). Mô hình dữ liệu: [docs/data-model.md](docs/data-model.md).

## Chạy thử trong 10 phút (Docker)

Cần Docker 25+ và Docker Compose v2.

```bash
cp deploy/.env.example deploy/.env      # đổi POSTGRES_PASSWORD
docker compose -f deploy/docker-compose.yml --env-file deploy/.env up --build
```

Mở http://localhost:3000, tạo dự án, kéo thả `samples/synthetic/intake.md`, bấm "Chuẩn hóa". Mặc định chạy **chế độ demo**: phản hồi LLM được phát lại từ `samples/synthetic/replay.json`, không cần khóa API và **không phải chất lượng model thật**. Dùng model thật: đặt `ANTHROPIC_API_KEY` và để trống `KB_DEMO_REPLAY` trong `deploy/.env`.

## Chạy local trên Mac để test

Hai cách: Docker (ít bước nhất) hoặc không Docker (dễ xem log). Cả hai mặc định ở chế độ demo; muốn dùng AI thật thì làm bước "Dùng AI của bạn".

### Cách A: Docker Desktop

```bash
brew install --cask docker                    # mở Docker Desktop một lần cho tới khi chạy
git clone https://github.com/PhucTran125/sdlc-brain && cd sdlc-brain && git checkout develop
cp deploy/.env.example deploy/.env            # đổi POSTGRES_PASSWORD
docker compose -f deploy/docker-compose.yml --env-file deploy/.env up --build
```

Mở http://localhost:3000. Dừng: Ctrl+C. Xóa cả dữ liệu: thêm `down -v`.

### Cách B: không Docker

```bash
brew install uv node@22 postgresql@18 && brew services start postgresql@18
createuser -s sdlc && createdb -O sdlc sdlc && psql -d postgres -c "ALTER USER sdlc PASSWORD 'sdlc'"
cp backend/.env.example backend/.env
make install && (cd frontend && npm ci)
cd backend && uv run alembic upgrade head
```

Mở ba cửa sổ terminal:

```bash
cd backend && uv run python -m sdlc_brain api      # cổng 8000
cd backend && uv run python -m sdlc_brain worker
cd frontend && npm run dev                          # cổng 3000
```

### Thử nhanh bằng demo

Mở http://localhost:3000, tạo dự án, kéo thả `samples/synthetic/intake.md`, bấm "Chuẩn hóa". Kết quả là phản hồi ghi sẵn, không phải chất lượng model.

### Dùng AI của bạn

Mở **Cài đặt AI** (http://localhost:3000/settings/llm) → **Thêm AI của tôi** → chọn nguồn:

| Nguồn | Cần nhập |
|---|---|
| Claude (trả phí) | Tên model (có gợi ý), khóa API từ console.anthropic.com |
| OpenAI / Codex (trả phí) | Tên model chat trong tài khoản, khóa API từ platform.openai.com |
| Ollama (máy bạn) | Cài Ollama, `ollama pull <model>`, nhập đúng tên model. Không cần khóa |
| LM Studio (máy bạn) | Tải model, bật Start Server ở mục Developer, nhập tên model. Không cần khóa |
| Khác (vLLM, gateway) | Địa chỉ máy chủ kết thúc `/v1`, tên model, khóa nếu có |

Địa chỉ máy chủ được điền sẵn; khi app chạy trong Docker/OrbStack, form tự dùng `host.docker.internal` thay cho `localhost` để gọi AI trên máy bạn (nếu Ollama không nhận kết nối từ container, chạy Ollama với `OLLAMA_HOST=0.0.0.0`). Bấm **Lưu và kết nối**: thanh trạng thái ở đầu mọi trang luôn hiện: xanh "Đã kết nối: <model>" khi agent (extractor, guard) trả lời, đỏ "Mất kết nối agent ..." kèm lỗi khi không gọi được, vàng khi chạy demo hoặc chưa gán agent. Thanh tự kiểm tra lại mỗi 30 giây bằng `GET /api/llm/status` (gọi nhẹ `/models`, không tốn token). Muốn lưu khóa API trong app cần đặt `KB_SECRET_KEY` (≥ 32 ký tự); không thì dùng tên biến môi trường trong Tùy chọn nâng cao. Phần nâng cao (khả năng model, đơn giá) đã tự điền theo nguồn.

Rồi tắt chế độ demo: xóa dòng `KB_DEMO_REPLAY` trong `backend/.env`, hoặc đặt `KB_DEMO_REPLAY=` (rỗng) trong `deploy/.env`, khởi động lại api và worker.

Cách dùng tệp thay cho giao diện: sao chép `config/llm.yaml` ra thư mục riêng (Docker: đặt `KB_CONFIG_DIR`), sửa mục `roles` trỏ `extractor` và `guard_llm` tới profile mình muốn.

Guard LLM chỉ chặn sau khi model qua thẩm định (nút **Chạy thẩm định** trên trang Cài đặt AI, hoặc `cd backend && uv run kb qualify`). Trước đó phát hiện của nó chỉ là cảnh báo.

### Mở MR vào kho tri thức GitHub

1. Tạo một kho GitHub riêng cho tri thức, có nhánh `main` (đã có ít nhất một commit).
2. Tạo fine-grained token chỉ cho kho đó, quyền Contents và Pull requests: Read and write. Đặt `KB_GIT_TOKEN` (và `KB_GIT_BASE_BRANCH` nếu nhánh gốc không phải `main`) vào `backend/.env` hoặc `deploy/.env`; khởi động lại.
3. Trong dự án trên web, mục "Kho tri thức trên Git": chọn GitHub, nhập `chu-so-huu/ten-kho`, Lưu. Sau khi bài nộp đạt, bấm mở MR.

### Chạy thử với bộ IT-helpdesk thật

Bộ này chỉ giữ cục bộ trong `samples/real/it-helpdesk/` (không commit). Tạo dự án mới, kéo thả 5 tệp `.md`/`.yaml` (và các ảnh trong `images/` nếu profile `extractor` có `vision: true`), bấm "Chuẩn hóa". Mong đợi: guard bắt 5 mâu thuẫn ghi trong `samples/real/it-helpdesk/README.md`. Điều này chỉ đúng nếu model thật làm được; chưa đo. Ngân sách mỗi bài nộp mặc định 5 USD (`KB_BUDGET_USD_PER_SUBMISSION`).

## Phát triển

Cần Python 3.13 với `uv`, Node 22, PostgreSQL 16+ (test cần một DB rỗng `sdlc_test`).

```bash
make install                      # backend (uv sync)
cd frontend && npm ci && cd ..
make check                        # ruff, mypy --strict, pytest
make cov                          # coverage: tổng >= 60%, lõi >= 80%
make security                     # bandit, pip-audit, npm audit
make web                          # eslint, tsc, vitest, next build
make e2e                          # Playwright + axe (WCAG 2.2 AA); cần CHROMIUM_PATH nếu không cài trình duyệt
make mutation                     # mutation test cho kiểm quote
make openapi                      # xuất docs/openapi.json và client TypeScript
```

Chạy không cần DB: `cd backend && uv run kb run ../samples/synthetic/intake.md --replay ../samples/synthetic/replay.json --out ../out`.

Đo guard trên bộ lỗi cài sẵn: `uv run kb eval --machine-only`; với model thật: `uv run kb eval` (cần khóa) và `uv run kb qualify` để ghi kết quả thẩm định vào DB.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `backend/src/sdlc_brain/core` | Lõi thuần: chuẩn hóa, tách đoạn, kiểm quote, cấp id, 8 loại mục, render md+YAML |
| `.../llm` | Lớp provider theo vai trò (anthropic, openai_compatible cho Ollama/vLLM), cache, ngân sách |
| `.../extract` | Extractor theo pha, chia đoạn, kiểm quote, khử trùng, sửa có đích |
| `.../guard` | Guard máy (tiêu chí là dữ liệu) và guard LLM, verdict, báo cáo |
| `.../ingest`, `store` | Đọc md/txt/docx/pdf/JSON/YAML/OpenAPI/ảnh, kiểm upload, kho file thô bất biến |
| `.../services`, `worker`, `api` | Xử lý bài nộp, hàng đợi Postgres, API FastAPI (OpenAPI 3.1, lỗi RFC 9457) |
| `.../githost` | GitLab và GitHub, chỉ ghi trong `kb/` |
| `.../evalset` | Bộ lỗi cài sẵn, `kb eval`, thẩm định model |
| `frontend/` | Next.js (TypeScript strict): tiếp nhận, đối chiếu hai bên, báo cáo guard, trả lời Q, MR |
| `config/` | `llm.yaml` (profile và vai trò), `guard.yaml` |
| `samples/synthetic/` | Mẫu nhỏ commit được, kèm phản hồi ghi sẵn cho demo |

`samples/real/` chỉ giữ cục bộ (đã `.gitignore`): repo này công khai, không đưa dữ liệu nội bộ lên.

## Giới hạn đã biết

- Chưa gọi Claude thật trong CI hay trong lần phát triển này (cần khóa API): mọi số liệu recall/báo động giả của guard LLM là **chưa đo** cho đến khi chạy `kb eval` với model thật.
- Docker image và `docker compose up` chưa chạy được trong môi trường phát triển (không có Docker daemon); cấu hình đã qua `docker compose config`.
- Đăng nhập GitHub OAuth, kiểm tra kết nối và thẩm định model từ giao diện mới được test bằng server giả, chưa thử với GitHub hay model thật. Chế độ `dev` chỉ để thử trên máy của bạn. Xem mục Production trong [docs/ops.md](docs/ops.md).
- Đọc OCR/ảnh tiếng Việt chưa đo; ghi âm để giai đoạn 2.
