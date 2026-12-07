---
id: FEAT-0003
type: FEAT
status: draft
title: Duyệt đơn hàng giá trị cao
owner: ba-nguyen
source:
  - { raw: raw/2026-12-03-intake-khach.md, loc: "§7.1", quote: "trưởng phòng phải duyệt được ngay trên điện thoại" }
priority: must             # must | should | could | wont
actors: [ACT-truong-phong, ACT-nv-ban-hang]
rules: [RULE-0007]
related: [PROC-duyet-don, ENT-order]
code_refs: []
---

## Mục tiêu
<lợi ích kinh doanh, gắn với chỉ số thành công ở §1 của intake>

## User story
Là **trưởng phòng**, tôi muốn **duyệt hoặc từ chối đơn chờ duyệt**, để **đơn giá trị cao không bị chậm quá 1 ngày làm việc**.

## Phạm vi
- Trong phạm vi: duyệt, từ chối kèm lý do.
- Ngoài phạm vi: duyệt hàng loạt.

## Tiêu chí chấp nhận

### AC-FEAT-0003-1: Duyệt thành công
- rules: [RULE-0007]
- **Given** đơn DH-100 tổng 5.200.000 đ ở trạng thái "Chờ duyệt"
- **And** tôi đăng nhập là trưởng phòng của người tạo đơn
- **When** tôi bấm "Duyệt"
- **Then** đơn chuyển sang "Đã duyệt" và người tạo nhận thông báo trong vòng 1 phút

### AC-FEAT-0003-2: Người không có quyền bị chặn
- rules: [RULE-0007]
- **Given** đơn DH-100 ở trạng thái "Chờ duyệt"
- **When** nhân viên bán hàng cố gọi hành động duyệt
- **Then** hệ thống trả mã lỗi 403 và trạng thái đơn không đổi

## Yêu cầu phi chức năng
- NFR-1: Thao tác duyệt phản hồi trong 2 giây ở mức 95% với 50 người dùng đồng thời.

## Câu hỏi mở liên quan
- Q-0012 (blocking: false)
