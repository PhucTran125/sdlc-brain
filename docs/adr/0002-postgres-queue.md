# ADR-0002: Hàng đợi job trong PostgreSQL

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Số job mỗi ngày nhỏ (team 5–10 người). Thêm broker làm tăng thành phần phải vận hành.

## Các lựa chọn đã xét

- Redis + RQ/Celery
- Bảng `job` trong PostgreSQL, lấy bằng `SELECT ... FOR UPDATE SKIP LOCKED`
- Dịch vụ queue của cloud

## Quyết định

Dùng bảng `job` với trạng thái, số lần thử, `run_after`, `locked_by`, `locked_at` và visibility timeout. Test bằng Postgres thật.

## Hệ quả

Một CSDL duy nhất, giao dịch chung với dữ liệu nghiệp vụ. Phải tự viết thử lại có lùi dần, gia hạn job đang chạy và thu hồi job của worker chết. Không scale ngang vô hạn, chấp nhận ở quy mô này.
