# ADR-0015: Cấu hình LLM trong DB, khóa API mã hóa, đọc lại ở mỗi job

* Trạng thái: đã thay bằng ADR-0020
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Mỗi người dùng tự chọn AI của mình (ADR-0014). Sửa `config/llm.yaml` rồi khởi động lại không phù hợp với người không quản trị máy chủ, và khóa API không nên nằm trong tệp.

## Các lựa chọn đã xét

- Chỉ tệp YAML và biến môi trường
- Lưu profile và khóa trong DB, khóa mã hóa bằng `KB_SECRET_KEY`
- Dùng kho bí mật ngoài (Vault, cloud KMS)

## Quyết định

Bảng `llm_profile` và `llm_setting` giữ profile, khóa đã mã hóa (Fernet, khóa dẫn xuất HKDF) và vai trò. DB có profile thì DB thắng; DB trống thì dùng YAML và giao diện cho nhập vào DB. Worker dựng provider từ cấu hình ở mỗi job, nên không cần khởi động lại. Khóa chỉ ghi, không trả về, không vào log hay audit. Tên biến môi trường (`api_key_env`) vẫn dùng được cho ai muốn khóa nằm ở máy chủ. Thẩm định chạy qua hàng đợi (job `qualify`, một lần thử) vì tốn tiền và lâu.

## Hệ quả

Ai có `KB_SECRET_KEY` và DB đọc được khóa; mất `KB_SECRET_KEY` thì phải nhập lại khóa. Chưa có xoay khóa tự động. Kho bí mật ngoài là hướng nâng cấp khi cần.
