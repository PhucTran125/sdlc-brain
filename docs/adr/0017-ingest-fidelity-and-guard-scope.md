# ADR-0017: Đọc bảng giữ cột, hạng 0 cho quyết định, phạm vi A06 và FEAT backlog

* Trạng thái: chấp nhận
* Ngày: 2026-12-17

## Bối cảnh và vấn đề

Chạy bộ IT-helpdesk (đã rút gọn) cho 48 lỗi chặn trên 137 mục. Bốn nguyên nhân thuộc về thiết kế, không phải model:

1. Đọc bảng md bỏ ô trống nên mất cột (không phân biệt khóa chính và khóa ngoại), và `\|` tách ô.
2. Hạng nguồn chỉ theo loại tệp, nên bản OpenAPI (hạng 2) thắng bản đánh giá đã chốt (md, hạng 3).
3. A06 đòi mọi RULE có AC, kể cả quy ước kỹ thuật của API và CSDL.
4. FEAT bắt buộc có AC nên danh sách tính năng chưa mô tả không đưa vào được.

## Quyết định

1. Hàng bảng được ghi dạng `Cột: giá trị` theo hàng tiêu đề; ô trống bị bỏ nhưng các ô còn lại giữ nhãn cột; `\|` ở lại trong một ô.
2. Hạng 0 là tài liệu quyết định: tên tệp chứa `quyet-dinh`, `decision` hoặc `danh-gia`, hoặc có từ ba nhãn `[Đã chốt]`. Chỉ áp cho md, txt, ghi chú. Hạng 0 thắng mọi nguồn; mâu thuẫn K03 giữa hạng 0 và nguồn khác là cảnh báo "nguồn cũ lệch quyết định", không chặn. Đoạn `[Đề xuất]` hoặc `[Suy luận]` không viết thành quy tắc chắc chắn (prompt extract-v2).
3. `Rule.kind` là `business` hoặc `technical`. A06 chỉ áp cho `business`. (Mức độ đổi thành cảnh báo ở ADR-0021.)
4. `Feature.backlog = true` cho tính năng chỉ được liệt kê: không chặn A01, R11, và gộp thành một cảnh báo A13 (BA cần cung cấp PTYC chi tiết).
5. Thêm bảng điểm theo chuẩn (`score.md`, `score.json` do `kb run` ghi): Connextra, INVEST, Definition of Ready, Gherkin, ISO 29148, ISO 29119-3 và ISTQB. Đó là chỉ báo máy đo, không thay đáp án chuẩn của BA.

## Hệ quả

- Prompt extractor đổi sang `extract-v2`; cần chạy lại `kb eval` và thẩm định guard với model thật.
- Quyết định 2 và 4 dựa vào model gắn đúng `kind` và `backlog`; chưa kiểm chứng với model thật.
- Chưa sửa: T04 báo sai trên Q mâu thuẫn hai đoạn; R06, R07 sinh nhiều cảnh báo không xử lý được; K08 chưa tự tách MR.
