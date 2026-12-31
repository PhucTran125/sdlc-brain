# ADR-0020: Token Git của từng người, merge trong ứng dụng, không có AI chung

* Trạng thái: chấp nhận, thay ADR-0015; thay phần token Git và AI của ADR-0014, phần duyệt của ADR-0010
* Ngày: 2026-12-31

## Bối cảnh và vấn đề

Một token Git chung làm mọi MR mang tên một người, và ai cấu hình được dự án cũng với tới repo của dự án khác. Duyệt làm trên Git nên ứng dụng không biết ai được duyệt. Cấu hình AI chung trái với quyết định mỗi người dùng AI của mình.

## Các lựa chọn đã xét

- Token chung cho cả hệ thống
- Token theo dự án
- Token của từng người

## Quyết định

- Mỗi người nhập token Git của mình, mã hóa bằng `KB_SECRET_KEY`. Đọc kho, mở MR và merge đều dùng token của người bấm, nên phải qua cả quyền trong ứng dụng lẫn quyền trên Git.
- Quản trị hệ thống khai danh sách máy chủ Git, không có API sửa địa chỉ. Hai dự án không dùng chung repo.
- Merge gửi kèm mã commit guard đã kiểm. Nội dung trên Git đã khác thì không merge từ ứng dụng.
- Mã mục được cấp lúc chuẩn hóa nên hai lô song song có thể trùng mã. Lúc mở MR, mục trùng với kho được cấp mã mới và sửa mọi chỗ nhắc tới, không cần AI.
- Người đề xuất rút lại được đề xuất. Đây cũng là lối ra khi kho bị đổi tên hoặc MR xung đột.
- Bỏ cấu hình AI trong ứng dụng. Máy chủ không gọi AI, trừ chế độ demo. Lệnh `kb` vẫn dùng `config/llm.yaml` của người chạy lệnh.

## Hệ quả

Cho tới khi có cách chạy bằng agent của từng người, web chỉ chuẩn hóa được ở chế độ demo, và không đọc được ảnh. Ai có cả DB lẫn `KB_SECRET_KEY` thì dùng được token của mọi người. Ứng dụng không ngăn được việc merge thẳng trên Git; phải giới hạn ở phần bảo vệ nhánh.
