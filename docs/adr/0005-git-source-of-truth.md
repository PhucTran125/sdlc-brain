# ADR-0005: Git là nguồn chân lý của KB; Git host qua giao diện

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

BA duyệt bản chuẩn hóa. Repo `sdlc-brain` ở GitHub, thiết kế gốc nói GitLab. Câu hỏi này Tran chưa trả lời.

## Các lựa chọn đã xét

- Chỉ GitLab
- Giao diện `GitHost` với adapter GitLab và GitHub
- CSDL làm nguồn chân lý

## Quyết định

Git (thư mục `kb/`, Markdown + YAML) là nguồn chân lý; Postgres chỉ chứa bản nháp và chỉ mục dẫn xuất. Giao diện `GitHost` có hai adapter, chọn bằng cấu hình.

## Hệ quả

Đổi Git host không đổi pipeline. Hai adapter cần test bằng server giả. Chỉ ghi vào `kb/`.
