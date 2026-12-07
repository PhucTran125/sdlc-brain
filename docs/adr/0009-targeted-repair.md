# ADR-0009: Vòng sửa có đích, id ổn định, dừng khi không tiến triển

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Sau vòng đầu, guard có thể báo lỗi mà extractor sửa được. Sinh lại toàn bộ tốn token, đổi id làm hỏng tham chiếu và bản MR.

## Các lựa chọn đã xét

- Chạy lại toàn bộ extractor
- Sinh lại chỉ các mục bị phát hiện chặn hoặc bị câu trả lời BA ảnh hưởng
- Để người sửa tay

## Quyết định

Sau vòng 1 các mục được cố định `key = id`. Vòng sửa gọi extractor theo từng loại mục cần sửa với JSON hiện tại, phát hiện, và câu trả lời BA; kết quả thay thế theo id, mục mới nhận id mới, mục không nhắc tới giữ nguyên. Phát hiện `fix_by=ba` không kích hoạt sửa tự động; hết 3 vòng hoặc tập lỗi chặn không đổi sau một vòng thì verdict là ESCALATED. Số vòng đếm cả vòng do BA trả lời.

## Hệ quả

Id và tham chiếu ổn định, chi phí sửa nhỏ. Hạn chế: một lỗi cần mục mới thuộc loại khác (ví dụ thiếu TC) phải được định tuyến bằng bảng tiêu chí; các tiêu chí chưa có trong bảng chỉ sửa được ở mục bị trỏ tới.
