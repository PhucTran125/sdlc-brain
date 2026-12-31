# ADR-0016: Đăng nhập GitHub OAuth, danh sách cho phép, giới hạn tần suất trong tiến trình

* Trạng thái: đã thay bằng ADR-0019
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Kho tri thức đích là GitHub (ADR-0014) và ứng dụng cần chạy production, nhưng chế độ `dev` chỉ có một người dùng giả.

## Quyết định

- `KB_AUTH_MODE=oauth` dùng GitHub OAuth (scope `read:user`), `state` ngẫu nhiên lưu cookie 10 phút, cookie phiên ký HMAC. Chỉ tên trong `KB_ADMINS` hoặc `KB_ALLOWED_USERS` được vào; thiếu cấu hình an toàn thì api không khởi động.
- Giới hạn tần suất cửa sổ trượt trong bộ nhớ theo IP, không thêm Redis (ADR-0002).
- Phân quyền theo từng dự án chưa làm: người được phép thấy mọi dự án.

## Hệ quả

Chạy nhiều bản sao api thì giới hạn tần suất nhân lên; cần thêm giới hạn ở proxy. Không thu hồi được từng phiên, chỉ đổi `KB_SESSION_KEY` để đăng xuất tất cả. Luồng OAuth mới test bằng server giả.
