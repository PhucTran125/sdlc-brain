---
id: TC-0031
type: TC
status: draft
title: Duyệt đơn 5.200.000 đ bởi trưởng phòng
owner: tester-tran
source: [{ derived_from: AC-FEAT-0003-1 }]
covers: [AC-FEAT-0003-1]   # bắt buộc, ít nhất một AC
kind: auto                 # auto | manual | complex
level: api                 # unit | api | e2e | manual
technique: equivalence     # equivalence | boundary | negative | state-transition
priority: high
automation_ref: tests/api/test_approve_order.py::test_approve_ok   # để trống khi chưa code
related: [FEAT-0003, RULE-0007]
code_refs: []
---

## Điều kiện đầu
- Có tài khoản trưởng phòng TP01; đơn DH-100 tổng 5.200.000 đ, trạng thái "Chờ duyệt".

## Các bước
1. Đăng nhập bằng TP01.
2. Mở đơn DH-100, bấm "Duyệt".

## Kết quả mong đợi
- Trạng thái đơn = "Đã duyệt".
- Người tạo nhận thông báo trong 60 giây.

## Dữ liệu test
- order_total: 5200000; role: truong_phong
