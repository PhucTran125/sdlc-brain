# Hướng dẫn cho BA

## Quy trình

1. **Tiếp nhận.** Vào dự án, kéo thả file (md, txt, docx, pdf, json, yaml, ảnh) hoặc dán ghi chú. File không đọc được (ví dụ pdf scan không có lớp chữ) hiện lý do ngay; file trùng nội dung được nhận lại bản đã có.
2. **Chuẩn hóa.** Chọn các file, đặt tên lô, bấm "Chuẩn hóa". Trang lô tự cập nhật tiến độ.
3. **Đối chiếu.** Cột trái là tài liệu gốc, cột phải là bản chuẩn hóa. Bấm một đoạn gốc để thấy các mục trích nó; bấm mã mục hoặc thẻ `S-xxxx` để nhảy về đoạn gốc.
4. **Báo cáo guard.** "Lỗi chặn" phải hết thì mới mở được MR. "Cảnh báo (không xác minh được trích dẫn)" là phát hiện của LLM mà máy không tìm thấy trích dẫn, chỉ để tham khảo.
5. **Câu hỏi cho BA.** Chỗ nguồn mơ hồ hoặc mâu thuẫn được tạo thành câu hỏi. Trả lời xong bấm gửi: hệ thống chỉ sinh lại các mục bị ảnh hưởng. Câu trả lời của bạn được lưu như một nguồn hạng 1.
6. **Mở MR.** Khi kết quả là "Đạt" hoặc "Đạt, có cảnh báo", bấm "Mở MR để BA duyệt trên Git". Duyệt và merge diễn ra trên GitLab/GitHub.

## Thứ tự ưu tiên khi hai nguồn nói khác nhau

JSON/OpenAPI trước, rồi md, rồi docx/pdf, ảnh sau cùng; ghi chú dán và câu trả lời của BA trên hết. Nếu mâu thuẫn là thật thì hệ thống không tự chọn mà tạo câu hỏi cho bạn.

## Ký hiệu trong ghi chú buổi gặp

`[T]` thuật ngữ, `[R]` quy tắc, `[E]` ví dụ, `[?]` chưa rõ, `[!]` ưu tiên cao, `[X]` ngoài phạm vi. Mỗi dòng `[R]` và `[!]` phải ra một mục; mỗi `[?]` ra một câu hỏi. Mẫu ở `kb-templates/`.

## Khi lô báo lỗi hoặc "Cần người xử lý"

- "Lỗi": thường do vượt ngân sách hoặc model không trả lời; bấm "Chạy lại".
- "Cần người xử lý": đã hết 3 vòng sửa hoặc sửa mãi không tiến triển. Đọc báo cáo guard, bổ sung nguồn hoặc trả lời câu hỏi rồi chạy lại.
