# ADR-0004: Tự viết lớp provider LLM mỏng, không dùng LiteLLM

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Khách có thể cần AI local. Thư viện gateway có thể âm thầm bỏ tham số provider không hỗ trợ và có nhiều lỗ hổng được ghi nhận (Thoughtworks Radar 11/2026).

## Các lựa chọn đã xét

- LiteLLM
- any-llm-sdk
- Lớp tự viết với hai adapter

## Quyết định

Giao diện `LLMProvider`, profile khai báo khả năng, vai trò (extractor, guard_llm, light) trỏ tới profile, chính sách `local_only`. Adapter `anthropic` và `openai_compatible`. Tham số không hỗ trợ thì báo lỗi cấu hình.

## Hệ quả

Hành vi minh bạch, ràng buộc riêng của Claude gói trong một adapter. Phải tự bảo trì hai adapter. Model local chỉ được chặn MR sau khi qua `kb qualify`.
