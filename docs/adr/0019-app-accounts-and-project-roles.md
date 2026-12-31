# ADR-0019: Tài khoản trong ứng dụng và vai trò theo dự án

* Trạng thái: chấp nhận, thay ADR-0016 và phần đăng nhập của ADR-0013
* Ngày: 2026-12-31

## Bối cảnh và vấn đề

Đăng nhập GitHub buộc mọi người có tài khoản GitHub, và ai được phép vào cũng thấy mọi dự án. Công ty muốn dùng mã nhân viên, và mỗi người chỉ thấy dự án của mình.

## Các lựa chọn đã xét

- Giữ OAuth của Git và suy quyền từ quyền trên repo
- Tài khoản và vai trò trong ứng dụng, bảng quyền cố định trong code
- Tài khoản trong ứng dụng, bảng quyền cho quản trị sửa

## Quyết định

- Mã nhân viên là chuỗi, giữ số 0 ở đầu, không phân biệt hoa thường. Quản trị hệ thống tạo tài khoản và đưa mật khẩu tạm; không có tự đăng ký.
- Phiên nằm trong DB thay cho cookie tự ký, để khóa tài khoản là mất hiệu lực ngay.
- Tám vai trò theo dự án, một người có thể có nhiều vai trò. Quản trị hệ thống là cờ trên tài khoản, quản lý mọi dự án nhưng không duyệt tài liệu; muốn duyệt thì tự thêm vai trò, có ghi nhật ký.
- Bảng quyền cố định ở `services/access.py`. Người ngoài dự án nhận 404, thành viên thiếu quyền nhận 403.
- Quản trị đầu tiên tạo bằng lệnh `kb create-admin`, không có mật khẩu mặc định.

## Hệ quả

Ứng dụng phải tự lo mật khẩu, khóa và khôi phục. Đổi bảng quyền phải sửa code và test. Chưa có xác thực hai lớp. Có thể thêm đăng nhập một lần của công ty sau mà không đổi phần vai trò.
