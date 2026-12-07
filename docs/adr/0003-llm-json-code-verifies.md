# ADR-0003: LLM chỉ trả JSON kèm quote, code kiểm quote và render

* Trạng thái: chấp nhận
* Ngày: 2026-12-07

## Bối cảnh và vấn đề

Cần chống bịa. Citations API của Claude không dùng chung với structured outputs. Model yếu hoặc local không có citations.

## Các lựa chọn đã xét

- Citations API của provider
- LLM trả JSON có `segment_id` + `quote` nguyên văn, code kiểm bằng so khớp sau chuẩn hóa NFC
- LLM tự viết Markdown

## Quyết định

LLM trả JSON theo schema phẳng; mỗi câu gắn `segment_id` và `quote`. Code kiểm quote (exact, fuzzy ≥ 0,9 gắn cờ, none bị loại), cấp id và render Markdown+YAML. `verified` do code đặt.

## Hệ quả

Không thể đưa vào KB câu không có quote thật, kể cả với model yếu. Quote thật chưa chắc đã diễn giải đúng nên guard LLM vẫn cần. Cách này không phụ thuộc provider.
