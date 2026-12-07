# ADR-0011: Guard LLM chạy bóng cho tới khi model được thẩm định

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Chưa có số đo recall và báo động giả của model guard; cho một model chưa kiểm chặn MR là rủi ro cả hai chiều.

## Các lựa chọn đã xét

- Luôn cho guard LLM chặn
- Chạy bóng tới khi đạt ngưỡng
- Tắt guard LLM

## Quyết định

Bảng `llm_qualification` giữ trạng thái theo (profile, vai trò, phiên bản prompt). `kb eval` đo trên bộ lỗi cài sẵn, `kb qualify` ghi kết quả. Ngưỡng bật: recall lỗi chặn >= 90% và báo động giả trên KB sạch <= 10% (theo tiêu chí hoàn thành do Tran duyệt), và số liệu phải do model thật đo. Chưa bật thì phát hiện LLM bị hạ thành cảnh báo `demoted`.

## Hệ quả

An toàn mặc định. Provider giả hoặc phát lại không bao giờ qua ngưỡng. Bộ lỗi cài sẵn còn nhỏ (8 lỗi LLM); cần mở rộng bằng dữ liệu thật trước khi tin vào ngưỡng.
