# ADR-0007: Phát hiện guard không có quote hợp lệ bị hạ thành cảnh báo

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

LLM chấm có thể báo lỗi sai hoặc không dẫn được bằng chứng. Tài liệu Cổng 0 ghi 'bỏ'; yêu cầu của Tran là hạ thành cảnh báo.

## Các lựa chọn đã xét

- Bỏ phát hiện
- Giữ nguyên mức
- Hạ thành cảnh báo gắn nhãn chưa xác minh

## Quyết định

Phát hiện LLM có quote xác minh được thì giữ mức gốc; không xác minh được thì hạ thành cảnh báo, gắn `demoted`, không tính vào chặn.

## Hệ quả

BA vẫn thấy tín hiệu mà guard không chặn nhầm. Nhiều cảnh báo chưa xác minh có thể gây nhiễu; theo dõi bằng chỉ số báo nhầm.
