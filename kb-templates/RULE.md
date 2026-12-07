---
id: RULE-0007
type: RULE
status: draft              # draft | approved | deprecated
title: Đơn trên 5 triệu cần trưởng phòng duyệt
owner: ba-nguyen
source:
  - raw: raw/2026-12-03-intake-khach.md
    loc: "§6"
    quote: "đơn trên 5 triệu thì phải trưởng phòng duyệt"   # nguyên văn, có trong raw
effective_from: 2026-01-01
effective_to: null
related: [ENT-order, ACT-truong-phong, FEAT-0003]
code_refs: []
extraction:
  confidence: high         # high | medium | low
  open_questions: [Q-0012]
---

## Phát biểu
Khi tổng giá trị đơn (chưa gồm thuế) lớn hơn 5.000.000 đ, hệ thống phải chuyển đơn sang trạng thái "Chờ duyệt" và chỉ trưởng phòng mới được duyệt.

## Điều kiện áp dụng
- Áp dụng cho đơn do nhân viên bán hàng tạo.

## Ngoại lệ
- Đơn của khách hàng hợp đồng khung: không cần duyệt.

## Ví dụ
| Tổng đơn | Kết quả mong đợi |
|---|---|
| 5.000.000 đ | Tự động duyệt (không vượt ngưỡng) |
| 5.000.001 đ | Chờ duyệt |
