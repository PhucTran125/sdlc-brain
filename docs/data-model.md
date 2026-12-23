# Mô hình dữ liệu

Nguồn chân lý của tri thức là Git; DB chỉ giữ trạng thái xử lý. Bảng khai báo ở `backend/src/sdlc_brain/db/models.py`, migration ở `backend/migrations/`.

```mermaid
erDiagram
    project ||--o{ raw_item : "có"
    project ||--o{ submission : "có"
    raw_item ||--o{ raw_segment : "tách thành"
    submission ||--o{ submission_raw : ""
    raw_item ||--o{ submission_raw : ""
    submission ||--o{ run : "ghi lượt gọi LLM"
    submission ||--o{ draft_item : "mục nháp theo vòng"
    draft_item ||--o{ source_ref : "trích dẫn"
    submission ||--o{ finding : "phát hiện theo vòng"
    submission ||--o{ question : "câu hỏi cho BA"
    raw_item ||--o| question : "câu trả lời (answer_raw_id)"
```

| Bảng | Vai trò | Ghi chú |
|---|---|---|
| `project` | Dự án, Git host, cờ `local_only`, bộ đếm `next_segment` | Id đoạn `S-xxxx` cấp theo dự án nên ổn định giữa các bài nộp |
| `raw_item` | File thô bất biến | Duy nhất theo (project, sha256); `source_rank` 1 (ghi chú, trả lời BA) tới 5 (ảnh) |
| `raw_segment` | Đoạn của file thô | Khóa chính là (project, id `S-xxxx`), nên mỗi dự án đánh số riêng từ `S-0001`; dòng bắt đầu/kết thúc, đường dẫn tiêu đề |
| `submission`, `submission_raw` | Một lô chuẩn hóa và các file của nó | `status`: queued, processing, passed, warned, needs_ba, escalated, error, mr_opened, merged |
| `run` | Một lần gọi theo vai trò trong một vòng | Token, chi phí, phiên bản prompt, hash đầu vào |
| `draft_item` | Mục KB đã chuẩn hóa theo vòng | `model_json` để dựng lại, `content_sha` để kiểm toàn vẹn trước khi mở MR |
| `source_ref` | Trích dẫn của từng câu | `match` exact/fuzzy/none do code tính |
| `finding` | Phát hiện của guard | `method` machine hoặc llm, `fix_by` extractor hoặc ba, `demoted` |
| `question` | Mục Q và câu trả lời | Câu trả lời lưu thành raw loại `ba-answer` (hạng 1) |
| `job` | Hàng đợi | `SELECT ... FOR UPDATE SKIP LOCKED`, lùi theo cấp số nhân, trạng thái `dead` sau hết lượt; worker gia hạn `locked_at` khi đang chạy, `attempts` dùng để biết ai còn giữ job |
| `audit_event` | Nhật ký thao tác | Không chứa nội dung tài liệu |
| `llm_qualification` | Kết quả thẩm định model guard | `shadow` hoặc `enabled` |
| `llm_cache` | Cache kết quả theo hash (yêu cầu, profile, model, phiên bản prompt) | |

Không có bảng profile LLM: cấu hình ở `config/llm.yaml` (xem ADR-0004).
