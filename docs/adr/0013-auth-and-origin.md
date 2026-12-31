# ADR-0013: Xác thực dev + cookie ký HMAC, kiểm Origin cho thao tác ghi

* Trạng thái: chấp nhận phần kiểm Origin; phần đăng nhập đã thay bằng ADR-0019
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Cần đăng nhập đủ cho giai đoạn 1 mà chưa có GitLab OAuth app để thử.

## Các lựa chọn đã xét

- Chỉ dev
- OAuth GitLab đầy đủ
- Cookie ký tự quản và khung OAuth

## Quyết định

Chế độ `dev` dùng một người dùng cấu hình (chỉ để thử). Chế độ `oauth` dùng cookie phiên ký HMAC-SHA256, hết hạn 8 giờ, so khớp hằng thời gian; luồng trao đổi mã với GitLab chưa nối vì chưa có OAuth app. Mọi thao tác ghi kiểm `Origin` khớp `Host` hoặc `X-Forwarded-Host` (đứng sau proxy Next.js) hoặc nằm trong `KB_ALLOWED_ORIGINS`.

## Hệ quả

Có khung kiểm thử được; chưa dùng được trên môi trường nhiều người cho tới khi nối OAuth thật và chạy sau HTTPS với cookie Secure.
