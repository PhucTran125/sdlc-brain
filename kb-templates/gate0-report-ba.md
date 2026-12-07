## Kiểm định Cổng 0: PASS_WITH_WARNINGS
Commit abc1234 · vòng 2/2 · ruleset gate0-v1 · 14 mục · 0 blocker · 2 cảnh báo

| Chỉ số | Giá trị |
|---|---|
| AC có TC | 8/8 |
| Trích dẫn nguồn đã xác minh | 14/14 |
| Q chặn đang mở | 0 |

### BA cần quyết định (agent không quyết định được)
- RULE-0007 giả định ngưỡng 5 triệu là trước thuế (Q-0012, không chặn): cần khách xác nhận.
- FEAT-0003 đặt ưu tiên must: BA xác nhận.

### Cảnh báo (2)
| ID | Mục | Vấn đề | Gợi ý |
|---|---|---|---|
| R04 | FEAT-0003:18 | Động từ bị động, không rõ ai gửi thông báo | Nêu chủ thể |
| A12 | RULE-0007 | Ngưỡng thiếu TC biên n−1 | Thêm TC cho 4.999.999 đ |

### Đã sửa ở vòng 1 (2 blocker)
A08 (AC-FEAT-0003-2), T03 (RULE-0007)
