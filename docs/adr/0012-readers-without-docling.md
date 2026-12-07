# ADR-0012: Đọc docx/pdf bằng python-docx và pypdf trong giai đoạn 1

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Kế hoạch ban đầu dự kiến Docling. Docling nặng (mô hình, GPU tùy chọn) và chưa ai đo cho tiếng Việt.

## Các lựa chọn đã xét

- Docling
- python-docx + pypdf, ảnh qua profile có vision
- Dịch vụ OCR ngoài

## Quyết định

Giai đoạn 1 dùng python-docx (tiêu đề, danh sách, bảng thành markdown) và pypdf (lớp chữ). PDF không có lớp chữ được đánh dấu không đọc được kèm lý do, không tự OCR; ảnh đọc bằng profile có `vision` và quote kiểm lại bằng code. Giao diện `read_bytes` cho phép thay bằng Docling sau.

## Hệ quả

Cài đặt nhẹ, chạy offline. Mất bố cục phức tạp và PDF scan chưa hỗ trợ; đo trên bộ mẫu thật trước khi quyết định nâng cấp.
