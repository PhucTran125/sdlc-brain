# ADR-0001: Python và TypeScript, không dùng Rust cho web/API

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Một người làm trong 6 tuần. Nút cổ chai là cuộc gọi LLM (hàng chục giây) và đọc tài liệu, không phải xử lý HTTP. Thư viện đọc tài liệu (Docling) là Python.

## Các lựa chọn đã xét

- Python (FastAPI) + TypeScript (Next.js)
- Rust cho web/API
- FastAPI kèm HTMX thay Next.js

## Quyết định

Python 3.12 cho API, worker, guard; TypeScript cho giao diện. Next.js vì màn đối chiếu bôi sáng hai chiều cần React. Rust chỉ cân nhắc cho công cụ `kbcheck` ở giai đoạn sau, khi đã có số đo.

## Hệ quả

Vòng sửa và chạy nhanh khi prompt, template, checklist đổi liên tục. Hai ngôn ngữ nên cần client TypeScript sinh từ OpenAPI để không lệch.
