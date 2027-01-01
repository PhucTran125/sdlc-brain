# ADR-0014: Kho tri thức đích là GitHub; người dùng tự cấu hình AI của mình

* Trạng thái: chấp nhận; phần token Git và cấu hình AI đã thay bằng ADR-0020
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Kế hoạch ban đầu giả định kho đích là GitLab và chưa rõ ai cấp khóa model. Tran chốt (07/12/2026): dùng GitHub, và mỗi người dùng tự đặt AI của họ.

## Quyết định

- GitHub là host mặc định trên giao diện (adapter GitLab giữ nguyên, chọn được). Token đặt qua `KB_GIT_TOKEN`, nhánh gốc qua `KB_GIT_BASE_BRANCH`.
- Dự án không cấp khóa chung. Người triển khai sửa `config/llm.yaml` (hoặc thư mục trỏ bởi `KB_CONFIG_DIR` trong Docker), gán `roles` và đặt khóa bằng biến môi trường. Có sẵn profile `anthropic`, `ollama`, `openai_compatible`; `local_only` chặn profile gửi dữ liệu ra ngoài.
- Ngưỡng thẩm định guard LLM: recall lỗi chặn >= 90%, báo động giả <= 10% (Tran đồng ý). Mỗi model do người dùng chọn phải qua `kb qualify` trước khi guard LLM được chặn.
- Mọi thay đổi ở nhánh `develop`, chưa merge `master`.

## Hệ quả

Chất lượng phụ thuộc model người dùng chọn; hệ thống không bảo đảm gì cho tới khi `kb qualify` đạt. Chưa thử Ollama và GitHub thật.
