# ADR-0008: Cache kết quả LLM theo hash, phiên bản prompt và profile

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Sonnet 5.5 không cho đặt temperature nên không thể dựa vào temperature 0 để lặp lại. Cần cùng đầu vào cho cùng kết quả và tiết kiệm chi phí.

## Các lựa chọn đã xét

- Không cache
- Cache theo khóa (sha256 đầu vào, phiên bản prompt, profile, phiên bản schema)

## Quyết định

Mọi lần gọi LLM đi qua cache; trúng cache thì dùng lại kết quả đã lưu. Đổi bất kỳ thành phần nào của khóa thì gọi lại.

## Hệ quả

Chạy lại một lô cho cùng kết quả và không tốn token. Cần có lệnh xóa cache khi muốn đo lại.
