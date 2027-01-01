# Hướng dẫn cho người dùng

## Lần đầu

1. Nhận mã nhân viên và mật khẩu tạm từ quản trị hệ thống. Đăng nhập rồi đặt mật khẩu mới, ít nhất 12 ký tự.
2. Chưa thấy dự án nào thì nhờ quản trị dự án thêm mã nhân viên của bạn.
3. Vào **Tài khoản của tôi**, nhập token Git. Cần khi tạo lô ở dự án đã có kho, mở MR hoặc merge. Chỉ xem thì không cần.

## Ai làm được gì

| Việc | Vai trò |
|---|---|
| Xem dự án, tài liệu, kết quả | Mọi thành viên |
| Tải tài liệu, tạo lô, mở MR đề xuất | BA, Tester, Dev, Dev leader, Tech lead |
| Trả lời câu hỏi, duyệt và merge | BA, Dev leader, Tech lead |
| Quản lý thành viên, cấu hình kho | Quản trị dự án, quản trị hệ thống |

Bảng đầy đủ nằm trong ứng dụng: dự án, **Thành viên và quyền**, tab **Quyền của vai trò**.

## Quy trình

1. **Tiếp nhận.** Vào dự án, kéo thả file (md, txt, docx, pdf, json, yaml, ảnh) hoặc dán ghi chú. File không đọc được (ví dụ pdf scan không có lớp chữ) hiện lý do ngay; file trùng nội dung được nhận lại bản đã có.
2. **Chuẩn hóa.** Chọn các file, đặt tên lô, bấm "Chuẩn hóa". Trang lô tự cập nhật tiến độ.
3. **Đối chiếu.** Cột trái là tài liệu gốc, cột phải là bản chuẩn hóa. Bấm một đoạn gốc để thấy các mục trích nó; bấm mã mục hoặc thẻ `S-xxxx` để nhảy về đoạn gốc.
4. **Báo cáo guard.** "Lỗi chặn" phải hết thì mới mở được MR. "Cảnh báo (không xác minh được trích dẫn)" là phát hiện của LLM mà máy không tìm thấy trích dẫn, chỉ để tham khảo.
5. **Câu hỏi.** Chỗ nguồn mơ hồ hoặc mâu thuẫn được tạo thành câu hỏi. Trả lời xong bấm gửi: hệ thống chỉ sinh lại các mục bị ảnh hưởng. Câu trả lời được lưu như một nguồn hạng 1, nên chỉ BA, Tech lead và Dev leader trả lời được.
6. **Đề xuất.** Khi kết quả là "Đạt" hoặc "Đạt, có cảnh báo", bấm "Mở MR đề xuất". Lô chuyển sang "Chờ duyệt".
7. **Duyệt.** BA, Tech lead hoặc Dev leader xem phần đối chiếu rồi bấm "Duyệt và merge". Được tự duyệt đề xuất của mình. Ứng dụng chỉ merge đúng bản guard đã kiểm: ai sửa thêm trên Git sau đó thì phải merge trên Git.
8. **Rút đề xuất.** Muốn sửa lại hoặc MR bị xung đột thì bấm "Rút đề xuất": MR trên Git được đóng, lô trở về trạng thái đã đạt và mở lại được.

Mã của mục (ví dụ `RULE-0001`) có thể đổi lúc mở MR nếu kho đã có mục khác dùng mã đó. Danh sách mã đổi nằm trong mô tả MR.

## Thứ tự ưu tiên khi hai nguồn nói khác nhau

JSON/OpenAPI trước, rồi md, rồi docx/pdf, ảnh sau cùng; ghi chú dán và câu trả lời của BA trên hết. Nếu mâu thuẫn là thật thì hệ thống không tự chọn mà tạo câu hỏi cho bạn.

## Ký hiệu trong ghi chú buổi gặp

`[T]` thuật ngữ, `[R]` quy tắc, `[E]` ví dụ, `[?]` chưa rõ, `[!]` ưu tiên cao, `[X]` ngoài phạm vi. Mỗi dòng `[R]` và `[!]` phải ra một mục; mỗi `[?]` ra một câu hỏi. Mẫu ở `kb-templates/`.

## Khi lô báo lỗi hoặc "Cần người xử lý"

- "Lỗi": thường do vượt ngân sách hoặc model không trả lời; bấm "Chạy lại".
- "Cần người xử lý": đã hết 3 vòng sửa hoặc sửa mãi không tiến triển. Đọc báo cáo guard, bổ sung nguồn hoặc trả lời câu hỏi rồi chạy lại.
- "Chưa mở được MR": đọc lý do ngay trên trang lô, sửa rồi bấm lại.
- Không merge được: thông báo nói rõ cần làm gì, ví dụ token hết hạn, tài khoản Git chưa được merge vào nhánh gốc, hoặc MR có xung đột.
