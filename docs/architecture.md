# Kiến trúc sdlc-brain (mô hình C4, mức 1–3)

Quyết định chính nằm trong [docs/adr](adr/). Kế hoạch từng bước: [phase1-plan.md](phase1-plan.md).

## Mức 1: bối cảnh hệ thống

```mermaid
C4Context
  Person(ba, "BA / tester", "Đẩy tài liệu thô, trả lời câu hỏi, duyệt MR")
  System(app, "sdlc-brain", "Chuẩn hóa tài liệu thô thành mục KB có nguồn kiểm được")
  System_Ext(llm, "LLM", "Claude qua API, hoặc model local (Ollama, vLLM)")
  System_Ext(git, "Git host", "GitLab hoặc GitHub: kho tri thức, MR/PR")
  System_Ext(idp, "OAuth của Git host", "Đăng nhập, quyền theo dự án")
  Rel(ba, app, "Upload, xem đối chiếu, trả lời Q", "HTTPS")
  Rel(app, llm, "Trích xuất, chấm guard", "HTTPS / HTTP nội bộ")
  Rel(app, git, "Tạo nhánh kb-draft, commit, mở MR/PR", "REST")
  Rel(ba, git, "Duyệt và merge MR/PR", "HTTPS")
  Rel(app, idp, "OAuth", "HTTPS")
```

## Mức 2: container

```mermaid
C4Container
  Person(ba, "BA")
  Container(web, "Web", "Next.js, TypeScript", "Hộp tiếp nhận, đối chiếu song song, báo cáo guard, form Q")
  Container(api, "API", "FastAPI", "Upload, lô, SSE tiến độ, OpenAPI 3.1, lỗi RFC 9457")
  Container(worker, "Worker", "Python", "Chạy pipeline: ingest, trích xuất, guard, vòng sửa, mở MR")
  ContainerDb(db, "PostgreSQL", "Bảng nghiệp vụ + hàng đợi job (SKIP LOCKED)")
  ContainerDb(raw, "Kho file thô", "Thư mục / S3", "Bất biến, sha256")
  System_Ext(llm, "LLM")
  System_Ext(git, "Git host")
  Rel(ba, web, "HTTPS")
  Rel(web, api, "REST + SSE")
  Rel(api, db, "SQL")
  Rel(api, raw, "Ghi file thô")
  Rel(worker, db, "Lấy job, ghi kết quả")
  Rel(worker, raw, "Đọc file thô")
  Rel(worker, llm, "Gọi qua lớp provider")
  Rel(worker, git, "Mở MR/PR")
```

Triển khai: một máy bằng Docker Compose (`deploy/docker-compose.yml`: postgres, api, worker, web). Không Redis, không broker riêng (ADR-0002).

## Mức 3: thành phần trong backend

```mermaid
flowchart LR
  subgraph core["core (thuần, không I/O)"]
    text[text: NFC, slug]
    segment[segment: tách đoạn]
    quote[quote: kiểm trích dẫn]
    models[models: 8 loại mục]
    ids[ids: cấp id]
    render[render: md + YAML]
  end
  subgraph ingest["ingest"]
    readers[đọc md, txt, docx, pdf, ảnh, OpenAPI]
    rank[source_rank]
  end
  subgraph llm["llm"]
    profile[profile + local_only]
    adapters[anthropic, openai_compatible, fake]
    jsonout[parse + sửa JSON]
  end
  subgraph extract["extract"]
    prompts[prompt + schema theo loại]
    run[chạy song song + hậu xử lý]
  end
  subgraph guard["guard"]
    machine[lớp máy: quy tắc dạng dữ liệu]
    llmg[lớp LLM: mỗi nhóm một lượt]
    verdict[verdict + báo cáo]
  end
  subgraph pipeline["pipeline"]
    states[máy trạng thái lô]
    repair[vòng sửa ≤ 3]
  end
  githost[githost: GitLab, GitHub]
  services[services: ingest, process, submissions, mr]
  evalset[evalset: bộ lỗi cài sẵn, kb eval, kb qualify]
  store[store: RawStore]
  db[db + hàng đợi]
  api[api]
  worker[worker]
  readers --> segment
  run --> llm
  run --> quote
  run --> ids
  machine --> models
  llmg --> llm
  llmg --> quote
  pipeline --> extract
  pipeline --> guard
  pipeline --> githost
  services --> pipeline
  services --> githost
  evalset --> guard
  worker --> services
  worker --> db
  api --> services
  api --> db
  api --> store
```

Ranh giới:
- `core` không import mạng, DB hay LLM; mọi quy tắc khó nằm ở đây và có test dày (ADR-0003).
- Mỗi tích hợp ngoài (LLM, Git host, kho file) là một giao diện cùng một bản `fake` cho test.
- `pipeline` chỉ nối bước và ghi trạng thái, không chứa quy tắc nghiệp vụ.
- Kết quả LLM cache theo `(sha256 file thô, phiên bản prompt, profile)` (ADR-0008).

## Luồng dữ liệu một lô

```mermaid
sequenceDiagram
  participant BA
  participant API
  participant W as Worker
  participant L as LLM
  participant G as Git host
  BA->>API: upload file thô
  API->>API: lưu raw + sha256, tạo lô
  API-->>W: job (qua bảng job)
  W->>W: tách đoạn S-xxxx, xếp hạng nguồn
  W->>L: trích xuất theo loại mục (JSON + quote)
  W->>W: kiểm quote, cấp id, render
  W->>W: guard lớp máy
  W->>L: guard lớp LLM (nếu không còn blocker cấu trúc)
  alt đạt hoặc cảnh báo
    W->>G: nhánh kb-draft/<raw_id>, commit, mở MR/PR
  else có Q chặn
    W-->>BA: chờ trả lời (BA trả lời thành raw ba-answer, chạy lại phần ảnh hưởng)
  else lỗi extractor
    W->>L: tạo lại phần lỗi (tối đa 3 vòng)
  end
```

## Mô hình dữ liệu

Chi tiết cột ở [data-model.md](data-model.md).

```mermaid
erDiagram
  project ||--o{ raw_item : has
  project ||--o{ submission : has
  raw_item ||--o{ raw_segment : split_into
  submission ||--o{ submission_raw : includes
  raw_item ||--o{ submission_raw : used_in
  submission ||--o{ run : executes
  submission ||--o{ draft_item : produces
  draft_item ||--o{ source_ref : cites
  run ||--o{ finding : reports
  submission ||--o{ question : asks
  llm_profile ||--o{ llm_role_binding : bound
  llm_profile ||--o{ llm_qualification : qualified
```
