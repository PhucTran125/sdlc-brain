# ADR-0018: Id đoạn theo từng dự án, gia hạn job và quyền giữ job

* Trạng thái: chấp nhận
* Ngày: 2026-12-22

## Bối cảnh và vấn đề

Bản đầu dành cho team nội bộ, cần nhiều dự án cùng lúc. Ba lỗi nền chặn việc đó:

1. `S-xxxx` đếm lại từ đầu ở mỗi dự án nhưng là khóa chính toàn DB, nên dự án thứ hai không tải file lên được.
2. Job chết vì lỗi ngoài dự kiến không đổi trạng thái bài nộp, nên bài nộp kẹt và không có nút "Chạy lại".
3. Job chạy quá `KB_JOB_VISIBILITY_SECONDS` bị worker khác nhận lại dù worker cũ còn chạy.

## Quyết định

1. Khóa chính của `raw_segment` là (`project_id`, `id`). Thứ tự đọc lấy theo `ordinal`, không theo chuỗi id.
2. Job `process` hoặc `repair` hết lượt thử thì bài nộp chuyển sang `error` kèm tên loại lỗi và số job, không kèm nội dung lỗi vì có thể chứa nội dung tài liệu. Cấu hình AI sai thì báo ngay, không thử lại.
3. Worker gia hạn `locked_at` mỗi 1/3 thời gian chờ. `attempts` là mã quyền giữ job: worker chỉ ghi được kết quả khi số này chưa đổi. Job làm chết worker quá số lượt cho phép thì thành `dead`.

## Hệ quả

- Model local chậm không còn bị chạy trùng.
- Worker mất quyền giữ job vẫn chạy nốt và tốn token; chỉ kết quả bị bỏ.
- Hạ migration `a3c41d7e9b52` sẽ lỗi khi hai dự án đã có cùng id đoạn.
- Job `mr` bị lỗi vẫn chưa hiện trên giao diện.
