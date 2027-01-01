# ADR-0021: Quy tắc chưa gắn với tính năng là cảnh báo, không chặn

* Trạng thái: chấp nhận
* Ngày: 2027-01-02
* Thay quyết định 3 của ADR-0017 về mức độ của A06; phạm vi `business` giữ nguyên

## Bối cảnh và vấn đề

A06 đòi mọi quy tắc nghiệp vụ phải được một tiêu chí hoặc tính năng tham chiếu, và chặn lô nếu thiếu. Trên một bộ tài liệu thật, luật này chặn 64 quy tắc và gây ra gần hết các bước sửa, mà 24 trên 26 bước sửa trả về rỗng.

Các quy tắc bị chặn thuộc hai loại:

1. Có tính năng để gắn nhưng hai mục được trích ở hai phần khác nhau của tài liệu.
2. Không thuộc tính năng nào: quy tắc chung toàn hệ thống, lộ trình, hoặc thuộc việc chưa có tính năng.

Với loại 2, cách duy nhất để hết lỗi là gán một liên kết mà nguồn không nói.

## Quyết định

1. A06 là cảnh báo, người duyệt xử lý (`fix_by = ba`). Lượt sửa tự động không nhận A06 nữa.
2. Cách chạy bằng agent có thêm bước gắn quy tắc sau khi gộp: agent chọn tính năng mà quy tắc chi phối, và được phép bỏ qua. Mỗi liên kết được ghi lại để người duyệt xem.
3. Không tự tạo câu hỏi cho từng quy tắc chưa gắn, vì sẽ thành hàng chục câu hỏi không ai trả lời được.

## Hệ quả

- Lô có quy tắc chưa gắn vẫn duyệt được. Người duyệt cần nhìn cảnh báo A06: nó thường chỉ ra một tính năng còn thiếu.
- Cách chạy bằng API chưa có bước gắn, nên sẽ còn nhiều cảnh báo A06 hơn.
- Dự án muốn chặn như cũ thì đặt `severity` của A06 trong cấu hình guard; khi đó lỗi do người sửa, agent không tự sửa.
