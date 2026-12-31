# Mô hình dữ liệu

Nguồn chân lý của tri thức là Git; DB chỉ giữ trạng thái xử lý. Bảng khai báo ở `backend/src/sdlc_brain/db/models.py`, migration ở `backend/migrations/`.

```mermaid
erDiagram
    account ||--o{ auth_session : "đăng nhập"
    account ||--o{ project_member : "có vai trò"
    project ||--o{ project_member : "gồm"
    account ||--o{ git_token : "nhập token"
    git_server ||--o{ git_token : "dùng cho"
    git_server |o--o{ project : "chứa kho"
    account |o--o{ submission : "tạo, merge"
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
| `account` | Tài khoản theo mã nhân viên | `code` giữ nguyên như nhập, `code_key` để so trùng, `search_key` để tìm không dấu; `password_hash` Argon2id; `temp_password_until` có giá trị thì phải đổi mật khẩu |
| `auth_session` | Phiên đăng nhập | Chỉ lưu SHA-256 của cookie; hết hạn sau 8 giờ; khóa, đặt lại hay đổi mật khẩu thì xóa |
| `project_member` | Vai trò theo dự án | Một dòng cho mỗi vai trò |
| `git_server` | Máy chủ Git do quản trị khai | Địa chỉ không sửa được, chỉ thêm hoặc xóa |
| `git_token` | Token Git của từng người | Mã hóa bằng `KB_SECRET_KEY`; khóa tài khoản thì xóa |
| `project` | Dự án, máy chủ Git, kho, nhánh gốc, bộ đếm `next_segment` | Id đoạn `S-xxxx` cấp theo dự án nên ổn định giữa các bài nộp |
| `raw_item` | File thô bất biến | Duy nhất theo (project, sha256); `source_rank` 1 (ghi chú, trả lời BA) tới 5 (ảnh) |
| `raw_segment` | Đoạn của file thô | Khóa chính là (project, id `S-xxxx`), nên mỗi dự án đánh số riêng từ `S-0001`; dòng bắt đầu/kết thúc, đường dẫn tiêu đề |
| `submission`, `submission_raw` | Một lô chuẩn hóa và các file của nó | `status`: queued, processing, passed, warned, needs_ba, escalated, error, mr_opening, mr_opened, merged. `mr_sha` là commit guard đã kiểm; `mr_error` là lý do chưa mở được MR; `merged_by_id`, `merged_at` |
| `run` | Một lần gọi theo vai trò trong một vòng | Token, chi phí, phiên bản prompt, hash đầu vào |
| `draft_item` | Mục KB đã chuẩn hóa theo vòng | `model_json` để dựng lại, `content_sha` để kiểm toàn vẹn trước khi mở MR |
| `source_ref` | Trích dẫn của từng câu | `match` exact/fuzzy/none do code tính |
| `finding` | Phát hiện của guard | `method` machine hoặc llm, `fix_by` extractor hoặc ba, `demoted` |
| `question` | Mục Q và câu trả lời | Câu trả lời lưu thành raw loại `ba-answer` (hạng 1) |
| `job` | Hàng đợi | `SELECT ... FOR UPDATE SKIP LOCKED`, lùi theo cấp số nhân, trạng thái `dead` sau hết lượt; worker gia hạn `locked_at` khi đang chạy, `attempts` dùng để biết ai còn giữ job |
| `audit_event` | Nhật ký thao tác | Không chứa nội dung tài liệu |
| `llm_qualification` | Kết quả thẩm định model guard | `shadow` hoặc `enabled` |

Không có bảng cấu hình AI: máy chủ không giữ khóa AI nào (ADR-0020).

Cột `created_by`, `uploaded_by`, `actor` giữ tên dạng chữ lúc ghi; cột `*_id` đi kèm trỏ tới tài khoản, trống với dữ liệu có trước khi có tài khoản (nối bằng `kb link-user`).
