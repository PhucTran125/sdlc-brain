# ADR-0006: Thứ hạng nguồn khi nhiều file nói cùng một điều

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Bộ tài liệu thật (IT-helpdesk) có OpenAPI, md, docx, ảnh mô tả cùng thực thể và mâu thuẫn nhau.

## Các lựa chọn đã xét

- Không phân hạng, để guard bắt trùng
- Hạng cố định theo loại file
- Để BA chọn từng lần

## Quyết định

Hạng mặc định: JSON/OpenAPI/YAML có cấu trúc > md > docx/pdf > ảnh; ghi chú dán và `ba-answer` trên cùng. Dùng khi khử trùng và đề xuất khi mâu thuẫn. Mâu thuẫn thật thành câu hỏi Q kèm cả hai quote, BA quyết.

## Hệ quả

Ít mục trùng. Hạng chỉ là gợi ý: hệ thống không tự chọn bên thắng khi mâu thuẫn.
