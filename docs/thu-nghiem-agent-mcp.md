# Kết quả giai đoạn 0: agent của người dùng chuẩn hóa tài liệu

* Ngày chạy: 2026-12-31
* Kết luận: **hướng này đi được, kể cả với tài liệu thật.** Kết quả trên tài liệu dài là bản nháp tốt để BA duyệt, chưa vào kho ngay được. Việc còn lại ở mục "Phải xử lý ở giai đoạn 1".

## Đã thử gì

Claude Code trên máy, dùng tài khoản đang đăng nhập, không có khóa API. Agent kết nối vào máy chủ MCP nhỏ, nhận 8 phần việc cho `samples/synthetic/intake.md` (17 dòng, 13 đoạn), gửi kết quả về. Sau lần thử tài liệu thật, cách chia đã đổi thành 2 bước cho mỗi phần tài liệu. Máy chủ kiểm khuôn, trích dẫn, chạy guard máy và vòng sửa có sẵn của ứng dụng.

| Lần chạy | Model | Thời gian | Bị trả lại | Mục | Tiêu chí / testcase |
|---|---|---:|---:|---:|---:|
| Bấm nút | Opus 5.6 | 57 giây | 0 | 13 | 3 / 3 |
| Chat "chuẩn hóa giúp mình lô 12 với" | Sonnet 5.6 | 112 giây | 0 | 9 | 0 / 0 |
| Bấm nút | Sonnet 5.6 | 41 giây | 0 | 9 | 0 / 0 |
| Bấm nút, lần 2 | Sonnet 5.6 | 53 giây | 0 | 9 | 1 / 1 |
| Bấm nút | Haiku 5.5 | 76 giây | 1 | dừng giữa chừng | – |
| Bấm nút, sau khi sửa | Haiku 5.5 | 59 giây | 1 | 9 | 0 / 0 |
| Bấm nút, sau khi sửa, lần 2 | Haiku 5.5 | 60 giây | 1 | 10 | 0 / 0 |

Lần chat chạy với cấu hình và các skill riêng có sẵn trên máy. Một câu "tóm tắt giúp mình đoạn này" không kích hoạt skill, đúng như mong muốn.

Bảy lần trên và lần thử câu tóm tắt cộng lại tương đương khoảng 2,1 USD nếu tính theo giá API. Claude Code không báo phần trăm hạn mức gói đã dùng.

## Đều nhau tới đâu

**Phần cốt lõi giống nhau ở cả 6 lần chạy trọn:** thuật ngữ, 2 vai trò, 2 quy tắc, thực thể đơn hàng, tính năng duyệt trên điện thoại và câu hỏi "trước hay sau thuế". Không lần nào bỏ sót đoạn cần có. Mọi trích dẫn đều đúng nguyên văn.

**Phần khác nhau là tiêu chí chấp nhận và testcase:** từ 0 tới 3. Tài liệu chỉ có một dòng về tính năng, model mạnh ghép từ các dòng khác thành tiêu chí, model còn lại để trống.

## Lỗi tìm thấy và đã sửa trong bản thử

- Agent viết nguyên câu hỏi vào ô chỉ nhận mã. Giờ máy chủ trả lại ngay kèm cách sửa.
- Phần sửa không nói cách kết thúc khi nguồn thiếu căn cứ, nên Haiku dừng giữa chừng. Giờ có lối ra rõ ràng.
- Kết luận trả về là mã như `FAIL`. Giờ là "Cần BA trả lời câu hỏi".

## Thử trên tài liệu thật

Ba tài liệu của một chức năng đang làm: danh sách tính năng, đặc tả yêu cầu có bảng, và bản đánh giá thiết kế đã chốt ngược với đặc tả ở vài chỗ. Tổng 945 đoạn, chia 14 phần. Chạy bằng Sonnet 5.6. Nội dung không đưa vào repo.

| Đo được | Kết quả |
|---|---|
| Thời gian | 17 phút, không bị ngắt |
| Chi phí tính theo giá API | 6,2 USD |
| Lần gửi / bị trả lại | 61 / 2 |
| Mục trích ra | 379, trong đó 202 quy tắc, 59 tính năng, 59 testcase, 29 câu hỏi |
| Trích dẫn đúng nguyên văn | 100% |
| Kết luận của guard | Còn lỗi, cần người xử lý |

**Làm tốt:** đủ 11 trên 11 chức năng; tài liệu đã chốt thắng tài liệu cũ; 4 chỗ mâu thuẫn được nêu thành câu hỏi cho BA; phần tác giả ghi là đề xuất vẫn mang chữ "Đề xuất".

**Chưa tốt:**

- **Trùng tính năng.** 6 cặp mô tả cùng một việc, vì mỗi phần được đọc riêng.
- **Thiếu luồng chính.** 4 chức năng chỉ có tiêu chí cho trường hợp lỗi. 6 trên 22 luồng thay thế không được trích.
- **Câu hỏi đã có đáp án.** 3 trên 8 câu hỏi chặn được trả lời ở tài liệu đọc sau, nhưng không tự đóng.
- **Quy tắc kỹ thuật lẫn vào nghiệp vụ.** 59 trên 202 quy tắc là kỹ thuật.
- **Guard ồn.** Cả 202 quy tắc đều bị cảnh báo thiếu ví dụ hoặc ngoại lệ. Luật từ mơ hồ bắt nhầm, ví dụ dấu "..." trong đoạn mã và chữ "khoảng thời gian".
- **Vòng sửa phí công.** 14 trên 32 bước sửa trả về rỗng, phần lớn do luật A06.

**Lỗi mất dữ liệu, đã sửa ở bản thử:** tiêu chí thiếu "Given" bị bỏ âm thầm, rồi testcase trỏ tới tiêu chí đó bị báo liên kết sai. Giờ máy chủ trả lại kèm lý do. Cách chạy bằng API vẫn còn lỗi này.

## Sau khi thêm bước gộp cuối lô

Chạy lại từ đầu trên đúng ba tài liệu đó, cùng model.

| | Trước | Sau |
|---|---:|---:|
| Thời gian | 17 phút | 14 phút |
| Chi phí tính theo giá API | 6,2 USD | 5,9 USD |
| Tính năng | 59 | 34 |
| Chức năng thiếu tiêu chí luồng chính | 4 / 11 | 0 / 11 |
| Luồng thay thế có tiêu chí | 15 / 22 | 18 / 22 |
| Tính năng trùng | 6 cặp | 2 mục |
| Câu hỏi chặn BA | 8 | 3 |
| Kết luận của guard | Còn lỗi | Còn lỗi |

Số liệu mỗi bên từ một lần chạy, nên một phần chênh lệch có thể do agent trích khác nhau giữa hai lần. Lần cho agent làm tiếp từ đúng dữ liệu cũ cũng đưa số chức năng thiếu luồng chính từ 4 về 0.

- Agent gộp 11 nhóm, đóng 3 câu hỏi. Không nhóm nào gộp nhầm hai việc khác nhau; 2 nhóm quy tắc làm rơi một chi tiết của mục bị gộp. Nội dung mục bị gộp được ghi lại để người duyệt xem.
- Máy chủ chặn một lượt gộp lấy đề xuất thay cho quy tắc chắc chắn.
- 2 mục trùng còn lại là dòng tóm tắt trong danh sách tính năng, mỗi dòng ứng với nhiều chức năng ở đặc tả.
- 24 trên 26 bước sửa trả về rỗng, gần như đều do luật A06. Đây là lý do chính khiến lô chưa đạt.

## Sau khi sửa luật A06

Cho agent làm tiếp từ dữ liệu của lần chạy trên, chạy hai lần độc lập.

| | Trước | Sau, lần 1 | Sau, lần 2 |
|---|---:|---:|---:|
| Quy tắc chưa gắn với tính năng | 64, chặn | 29, cảnh báo | 25, cảnh báo |
| Bước sửa tự động | 26 | 3 | 3 |
| Thời gian từ bước này tới hết | 91 giây | 45 giây | 46 giây |
| Kết luận | Còn lỗi, cần người xử lý | Cần BA trả lời câu hỏi | Cần BA trả lời câu hỏi |

- Hai lần để trống 24 quy tắc giống nhau. Phần lớn là quy tắc chung toàn hệ thống, lộ trình, hoặc thuộc việc chưa có tính năng, ví dụ báo cáo và thông báo.
- Vài liên kết còn lỏng: quy tắc về quyền chung bị gắn vào một tính năng hẹp hơn. Người duyệt xem trong `gop.json`.
- Lúc đó lô còn bị chặn bởi 3 câu hỏi thật và 6 báo động từ mơ hồ.

## Sau khi sửa luật từ mơ hồ

Cả 10 chỗ luật này bắt ở các lần chạy trên đều là nhầm: thông báo trên màn hình, đoạn mã, cụm có nghĩa rõ như "khoảng thời gian", và "nhiều" với nghĩa hơn một. Luật vẫn chặn, chỉ đổi cách nhận ra. Danh sách từ và cụm được phép nằm ở `backend/src/sdlc_brain/guard/ambiguity_vi.yaml`.

Chạy lại phần cuối với agent thật: lô chỉ còn bị chặn bởi 3 câu hỏi cần BA trả lời.

## Phải xử lý ở giai đoạn 1

1. **Luật A06:** đã sửa, xem ADR-0021.
2. **Quy định rõ khi nào được viết tiêu chí từ nguồn ngắn,** để số tiêu chí và testcase không phụ thuộc vào model.
3. **Hoàn thiện bước gộp cuối lô** (M4): dòng tóm tắt ứng với nhiều chức năng, và tính năng chỉ có tên nhưng được mô tả ở tài liệu khác.
4. **Giảm nốt báo động giả của guard** (M5) và sửa lỗi bỏ tiêu chí ở cách chạy bằng API (M6).

## Chưa biết

- Độ ổn định trên tài liệu dài: mới chạy một lần, với một model. Chưa có người làm nghiệp vụ duyệt kết quả.
- Sơ đồ và ảnh trong tài liệu: chưa đọc.
- Codex, Antigravity, Ollama.
- BA không quen dòng lệnh dùng có được không.
- Làm tiếp sau khi hết hạn mức: máy chủ gửi lại được phần đang dở (có test), nhưng chưa thử với agent thật.

## Chạy lại

```bash
cd backend && uv run --extra agent kb agent-mcp ../samples/synthetic/intake.md --lot 12 --name "Duyệt đơn hàng"
```

Rồi ở cửa sổ khác, trong thư mục gốc của repo:

```bash
claude mcp add --transport http sdlc-brain http://127.0.0.1:8765/mcp && claude --plugin-dir agent-kit "chuẩn hóa lô 12"
```

Bản thử chỉ mở trên máy này, chưa có token, và lưu lô trong bộ nhớ: tắt lệnh là mất phần đang làm.
