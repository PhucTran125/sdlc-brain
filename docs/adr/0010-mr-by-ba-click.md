# ADR-0010: MR do BA chủ động mở, kiểm toàn vẹn nội dung và chỉ ghi trong kb/

* Trạng thái: chấp nhận; người mở và cách duyệt đã đổi ở ADR-0020
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Mở MR là hành động đẩy nội dung ra ngoài hệ thống (Git host). Kế hoạch yêu cầu chỉ mở khi PASS hoặc PASS_WITH_WARNINGS, chỉ ghi vào `kb/`.

## Các lựa chọn đã xét

- Tự mở MR khi guard đạt
- BA bấm mở MR
- Chỉ xuất file để BA tự commit

## Quyết định

BA bấm 'Mở MR'; job `mr` dựng lại từng file từ mô hình đã lưu, so `content_sha` với bản guard đã kiểm (lệch thì từ chối), ghi nhánh `kb-draft/s<id>` bằng một commit nhiều file, mở MR/PR kèm báo cáo Cổng 0 và commit được kiểm. Mọi đường dẫn ghi phải bắt đầu bằng `kb/` và không chứa `..`. Id đã có trong kho Git được nạp trước khi cấp id.

## Hệ quả

Không có nội dung ra ngoài khi BA chưa đồng ý; bớt một bước tự động. Có thể thêm tự động mở sau nếu Tran muốn (cờ cấu hình).
