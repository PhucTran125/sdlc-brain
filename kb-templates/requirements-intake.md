---
raw_id: RAW-2026-1203-01
type: intake            # intake | email | doc | recording
date: 2026-12-03
project: <tên dự án>
facilitator: <BA chủ trì>
attendees:
  - { name: <tên>, role: <vai trò ở phía khách>, decides: yes|no }
recording: <đường dẫn hoặc "không">   # ghi âm chỉ khi được khách đồng ý
confidentiality: internal | client-confidential
---

# Buổi thu thập yêu cầu: <chủ đề>

## 1. Bối cảnh và mục tiêu kinh doanh
- Vấn đề khách đang gặp (theo lời khách):
- Họ sẽ coi là thành công khi (chỉ số + con số + thời hạn):
- Ràng buộc cứng (ngày go-live, ngân sách, pháp lý, công nghệ bắt buộc):

## 2. Vai trò và người dùng (ACT)
| Vai trò | Mô tả | Được làm gì | Không được làm gì | Hệ thống ngoài? |
|---|---|---|---|---|

## 3. Quy trình nghiệp vụ (PROC)
### 3.1 Hiện tại (AS-IS)
Bước | Ai làm | Làm gì | Công cụ đang dùng | Nỗi đau
### 3.2 Mong muốn (TO-BE)
Bước | Ai làm | Làm gì | Kết quả | Ngoại lệ / khi sai thì sao

## 4. Thuật ngữ (TERM)
| Thuật ngữ khách dùng | Nghĩa | Từ đồng nghĩa / dễ nhầm với | Ví dụ |
|---|---|---|---|

## 5. Dữ liệu và trạng thái (ENT)
- Thực thể chính, thuộc tính bắt buộc, ai sở hữu:
- Vòng đời trạng thái: A → B → C; ai được chuyển, điều kiện gì, có được quay lại không:

## 6. Quy tắc nghiệp vụ (RULE)
Mỗi quy tắc một dòng, không gộp nhiều ý:
- [R] Khi <điều kiện> thì <ai> phải/không được <việc>
  - Ngoại lệ:
  - Hiệu lực từ ngày / đến ngày:
  - Căn cứ (luật, chính sách nội bộ, thói quen?):
  - Ai có quyền đổi quy tắc này:
  - Ví dụ thật: [E] ...

## 7. Tính năng mong muốn (FEAT)
### 7.x <tên tính năng>
- Người dùng muốn <làm gì> để <đạt lợi ích gì>:
- Ưu tiên (Must / Should / Could / Won't):
- Kịch bản mẫu từ trường hợp thật gần nhất (Given/When/Then, có số liệu):
  - Given ... When ... Then ...
- Kịch bản lỗi / ngoại lệ (nhập sai, mất mạng, không đủ quyền, trùng lặp):
- "Xong" được khách nghiệm thu bằng cách nào:

## 8. Yêu cầu phi chức năng (có con số)
| Nhóm | Yêu cầu đo được | Cách đo | Nguồn |
|---|---|---|---|
| Hiệu năng | vd 95% request < 2 giây với 500 user đồng thời | | |
| Bảo mật / phân quyền | | | |
| Tuân thủ / lưu vết (audit) | | | |
| Sẵn sàng / sao lưu | | | |

## 9. Tích hợp hệ thống ngoài
| Hệ thống | Hướng dữ liệu | Giao thức | Ai giữ tài liệu / liên hệ | Định dạng dữ liệu mẫu |
|---|---|---|---|---|

## 10. Ngoài phạm vi và giả định
- [X] Không làm trong đợt này:
- Giả định đang dựa vào (cần khách xác nhận):

## 11. Câu hỏi mở (Q)
| # | Câu hỏi | Ai trả lời được | Hạn | Chặn việc gì? (feature/AC) |
|---|---|---|---|---|

## 12. Xác nhận cuối buổi
- Đọc lại các [R] và [E] quan trọng cho khách; khách đồng ý / sửa gì:
- Người phía khách sẽ xác nhận bản trích xuất cuối cùng:
- Ngày hẹn buổi tiếp:
