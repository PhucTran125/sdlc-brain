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
- Đăng nhập OAuth GitLab mới có khung (cookie ký HMAC), chưa thử với GitLab thật. Chế độ `dev` chỉ để thử.
- Đọc OCR/ảnh tiếng Việt chưa đo; ghi âm để giai đoạn 2.
