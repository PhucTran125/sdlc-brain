# Kế hoạch triển khai SDLC Brain

* Cập nhật: 2026-12-31
* Trạng thái: đã chốt hướng và thứ tự giai đoạn (phân quyền đầy đủ ở giai đoạn 2, trước dev và tester). Mốc ngày còn là đề xuất. Giai đoạn 0 đã xong ngày 2026-12-31, đạt
* Đối chiếu với code ở `develop`, commit `7fa89fd`

## Các giai đoạn

Mỗi giai đoạn là một gói dùng được ngay, ứng với một bước trong quy trình phát triển phần mềm. Xong và dùng thử đạt thì mới sang giai đoạn sau.

| Giai đoạn | Bước trong quy trình | Ai dùng | Số việc |
|---|---|---|---:|
| [0. Thử hướng đi](#giai-đoạn-0-thử-hướng-đi) | Chuẩn bị | Người làm | 1 |
| [1. Kho tri thức](#giai-đoạn-1-kho-tri-thức) | Phân tích yêu cầu | BA, Tech lead, Dev leader | 44 |
| [2. Tài khoản và phân quyền đầy đủ](#giai-đoạn-2-tài-khoản-và-phân-quyền-đầy-đủ) | Nền cho mọi bước sau | Quản trị, mọi người | 9 |
| [3. Thiết kế](#giai-đoạn-3-thiết-kế) | Thiết kế | Tech lead | 4 |
| [4. Lập trình](#giai-đoạn-4-lập-trình) | Lập trình | Dev, Dev leader | 4 |
| [5. Kiểm thử](#giai-đoạn-5-kiểm-thử) | Kiểm thử | Tester | 5 |
| [6. Quản lý và mở rộng](#giai-đoạn-6-quản-lý-và-mở-rộng) | Vận hành, theo dõi | PM, mọi người | 10 |

### Timeline đề xuất

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  excludes weekends
  section 0. Thử hướng đi
  Làm và đo            :g0, 2027-01-04, 2027-01-06
  section 1. Kho tri thức
  Làm và review 5 bước  :g1, 2027-01-06, 2027-01-16
  Dùng thử              :t1, 2027-01-18, 2027-01-30
  section 2. Phân quyền
  Làm và review         :g2, 2027-02-15, 2027-02-20
  Dùng thử              :t2, 2027-02-22, 2027-02-27
  section 3. Thiết kế
  Làm và review         :g3, 2027-03-01, 2027-03-06
  Dùng thử              :t3, 2027-03-08, 2027-03-13
  section 4. Lập trình
  Làm và review         :g4, 2027-03-15, 2027-03-20
  Dùng thử              :t4, 2027-03-22, 2027-03-27
  section 5. Kiểm thử
  Làm và review         :g5, 2027-03-29, 2027-04-03
  Dùng thử              :t5, 2027-04-05, 2027-04-10
  section 6. Quản lý
  Làm và review         :g6, 2027-04-12, 2027-04-17
  Dùng thử              :t6, 2027-04-19, 2027-04-24
```

- Mốc ngày là đề xuất, chưa được chốt. Phần lớn thời gian dành cho review và dùng thử với người thật, vì đó là chỗ quyết định có đi tiếp được không.
- Thời gian viết code do Claude làm ước tính: giai đoạn 0 khoảng 1 giờ, giai đoạn 1 khoảng 6 đến 9 giờ, các giai đoạn sau 1 đến 2,5 giờ mỗi giai đoạn. Tính theo số việc, mỗi việc 10 đến 15 phút gồm cả test; chưa tính sửa theo phản hồi.
- Hai tuần đầu tháng 2 để trống vì Tết (mùng 1 là 06/02/2027) và để sửa theo phản hồi của giai đoạn 1.
- Muốn nhanh hơn: sau giai đoạn 2, ba giai đoạn 3, 4, 5 có thể làm song song nếu mỗi nhóm người dùng tự thử phần của mình. Khi đó xong khoảng cuối tháng 3.

**Vì sao chia như vậy:**

- **Đăng nhập có hai phần.** Giai đoạn 1 chỉ làm đủ để biết ai là ai và ai được duyệt. Phân quyền theo dự án để giai đoạn 2.
- **Trong lúc chạy giai đoạn 1, ai có tài khoản cũng thấy mọi dự án.** Vì vậy chỉ dùng với một nhóm nhỏ và không đưa dự án nhạy cảm vào.
- **Đọc lại kho nằm ngay ở giai đoạn 1,** vì thiết kế, lập trình và kiểm thử đều đọc từ kho.
- **Khóa API để cuối.** Người dùng chủ yếu dùng gói thuê bao. Từ giai đoạn 1, đường khóa API trên máy chủ tắt cho tới khi mỗi người có cấu hình riêng.

## Quyết định

1. **Đăng nhập bằng mã nhân viên và mật khẩu.** Quản trị tạo tài khoản và đưa cho người dùng, không có tự đăng ký. Mã nhân viên là chuỗi ký tự, không phải số.
2. **Ai dùng thì tự cấu hình AI của mình.** Không có AI chung, quản trị cũng không đặt AI cho hệ thống. Chưa có AI thì không chạy được các bước cần AI.
3. **Mỗi thao tác dùng AI của người bấm.** Người trả lời câu hỏi hoặc bấm chạy lại dùng AI của chính họ, không dùng AI của người tạo lô.
4. **Dev và tester luôn dùng AI tự cấu hình** khi code và kiểm thử.
5. **GitHub, GitLab chỉ là kho tri thức.** Không quyết định người dùng hay quyền trong ứng dụng.
6. **Mỗi dự án một repo riêng,** hai dự án không dùng chung repo.
7. **BA, Tech lead và Dev leader** được duyệt và merge mọi tài liệu vào kho, kể cả đề xuất của chính mình. Loại tài liệu (nghiệp vụ, kiến trúc...) chỉ để phân loại, không giới hạn người duyệt. Vai trò khác chỉ xem và đề xuất.
8. **Mỗi người dùng nhà cung cấp AI tùy ý:** Claude, Gemini, Codex (OpenAI) hoặc model chạy bằng Ollama.
9. **Người dùng chủ yếu dùng gói thuê bao,** không phải khóa API. Người dùng chọn "Chạy bằng agent của tôi": agent trên máy họ làm việc bằng gói của họ, xem "Cách chạy bằng agent". Điều này thay quyết định ngày 2026-12-22 là không chạy AI trên máy từng người.
10. **Hệ thống cung cấp sẵn prompt và skill** cho các tác vụ (chuẩn hóa tài liệu, sinh testcase), để đa số người dùng nhận kết quả có chất lượng như nhau, xem "Prompt và skill".
11. **Skill và rule của hệ thống là chuẩn quy trình chung của công ty,** người dùng không được sửa. Thấy chưa phù hợp thì gửi góp ý lên quản trị.
12. **Người dùng được có skill và rule riêng** cho agent của mình, ví dụ dev có skill viết code riêng. SDLC Brain không quản lý và không cần biết các skill này.

## Hôm nay khác ở đâu

| | Hôm nay | Cần thành |
|---|---|---|
| Đăng nhập | GitHub OAuth | Mã nhân viên và mật khẩu |
| Người dùng | Tên GitHub khai trong `KB_ADMINS`, `KB_ALLOWED_USERS` | Tài khoản lưu trong ứng dụng |
| Quyền | Hai mức, ai vào được cũng thấy mọi dự án | Vai trò theo từng dự án |
| Cấu hình AI | Một bộ chung, chỉ quản trị sửa được | Mỗi người một bộ riêng, không có bộ chung |
| Nơi AI chạy | Máy chủ gọi AI bằng khóa API | Agent của người dùng làm việc rồi gửi kết quả về; khóa API là cách phụ |
| Duyệt và merge | Làm trên Git, ứng dụng không biết ai được phép | BA, Tech lead, Dev leader, làm ngay trong ứng dụng |
| Kho Git | Repo riêng từng dự án, nhưng token, địa chỉ máy chủ và nhánh gốc dùng chung | Mỗi dự án có đủ cấu hình riêng |

## Giai đoạn 0: Thử hướng đi

**Mục tiêu:** Trả lời một câu: agent của người dùng có chuẩn hóa được tài liệu đúng khuôn không.

**Xong giai đoạn khi:** Kết quả đo trên tài liệu mẫu đủ tốt để đi tiếp. Không đạt thì dừng, xem lại cách chạy AI trước khi làm giai đoạn 1.

**Kết quả:** đạt trên tài liệu mẫu ngắn, chưa thử tài liệu dài. Xem [thu-nghiem-agent-mcp.md](thu-nghiem-agent-mcp.md).

- [x] **D1. Thử nhanh trước khi làm thật.** Một máy chủ MCP nhỏ, một agent, chạy trọn `samples/synthetic/intake.md`.
  - Xong khi: biết agent có trả đúng khuôn không, mất bao lâu, tốn bao nhiêu hạn mức. Kết quả kém thì xem lại hướng này trước khi làm tiếp.

## Giai đoạn 1: Kho tri thức

**Mục tiêu:** BA, Tech lead và Dev leader đưa tài liệu vào kho, từ bản thô tới bản đã duyệt, và đọc lại được.

**Xong giai đoạn khi:** Ba tài liệu thật đi trọn từ tải lên tới merge, do người thật làm, không cần hướng dẫn qua chat.

### Bước 1.1. Nền tối thiểu

- [ ] **A1. Tài khoản bằng mã nhân viên.** Giữ nguyên số 0 ở đầu, bỏ khoảng trắng thừa, không phân biệt hoa thường khi so trùng. Mật khẩu chỉ lưu dạng băm.
  - Xong khi: `00123` và `123` là hai tài khoản khác nhau; `nv01` và `NV01` là một.
- [ ] **A2. Quản trị tạo tài khoản** với mật khẩu ban đầu ngẫu nhiên, chỉ hiện một lần. Người dùng phải đổi mật khẩu ở lần đăng nhập đầu.
- [ ] **A3. Màn đăng nhập, đổi mật khẩu, quản trị đặt lại mật khẩu.** Giới hạn số lần thử theo cả tài khoản lẫn địa chỉ IP. Báo lỗi giống nhau dù sai mã hay sai mật khẩu.
- [ ] **A4. Tạo quản trị đầu tiên khi cài đặt,** bằng một lệnh trên máy chủ, không có mật khẩu mặc định.
- [ ] **A5. Khóa tài khoản.** Khóa hoặc đổi mật khẩu thì các phiên đang mở mất hiệu lực ngay.
- [ ] **A6. Gỡ đăng nhập GitHub OAuth,** `KB_ADMINS` và `KB_ALLOWED_USERS`. Giữ chế độ `dev` để thử trên máy.
- [ ] **A11. Quyền duyệt tạm.** Quản trị đánh dấu ai là BA, Tech lead hoặc Dev leader ngay trên tài khoản, áp dụng cho toàn hệ thống. Giai đoạn 2 thay bằng vai trò theo dự án.
- [ ] **K1. Đưa lên máy chủ có HTTPS.** Agent của người dùng phải kết nối được tới địa chỉ này. Sửa bản thiết kế deploy Oracle theo cách đăng nhập mới rồi mới làm.
- [ ] **K2. Sao lưu và khôi phục chạy được thật.** Script khôi phục hiện dừng ở bước kiểm checksum. Cần bản sao lưu ngoài máy chủ.

### Bước 1.2. Chuẩn hóa tài liệu

- [ ] **B2. Bỏ AI chung.** Không đọc `config/llm.yaml` hay khóa trong biến môi trường khi chạy ứng dụng. Bỏ ô nhập tên biến môi trường, nếu không người dùng có thể lấy bí mật của máy chủ. Chế độ demo và lệnh `kb` để thử trên máy vẫn giữ.
- [ ] **D2. Máy chủ MCP và token cá nhân.** Mỗi người tự tạo, thu hồi được, có hạn dùng, quyền đúng bằng quyền của họ trong ứng dụng (từ giai đoạn 2 là vai trò theo từng dự án). Khóa tài khoản thì token mất hiệu lực.
- [ ] **D3. Chia lô thành các phần việc chờ agent.** Worker hiện gọi AI rồi đứng chờ ngay trong một job. Cần dừng ở từng phần việc và chạy tiếp khi có kết quả.
- [ ] **D4. Công cụ cho agent:** xem việc đang chờ, nhận một việc, gửi kết quả, xem lỗi cần sửa. Kết quả sai khuôn hoặc trích dẫn không có thật thì bị trả lại kèm lý do.
- [ ] **D5. Bỏ dở và làm tiếp.** Hết hạn mức giữa chừng thì phần đã xong vẫn giữ. Phần việc đã nhận mà quá giờ thì trả về hàng chờ; hai agent không làm trùng một phần.
- [ ] **D7. Hướng dẫn cài theo từng công cụ:** Claude Code, Codex, Antigravity, và Ollama qua công cụ hỗ trợ nó. Mỗi loại một lệnh sao chép được, kèm nút kiểm tra kết nối.
  - Cần thử với BA không quen dòng lệnh: bản desktop của các công cụ có đủ dùng không.
- [ ] **D8. Trang lô hiện tiến độ của agent:** đang chờ, ai đang làm, còn mấy phần. Không hiện chi phí vì gói thuê bao không báo số tiền.
- [ ] **E1. Skill `sdlc-chuan-hoa`:** mọi bước chuẩn hóa tài liệu, gồm cả bỏ phần trùng và không liên quan. Ghi rõ khi nào dùng, gọi công cụ nào, khi nào phải dừng để hỏi người dùng.
  - Xong khi: chat bằng câu nói thường ngày thì agent chọn đúng skill; bộ câu thử có cả câu không được kích hoạt.
- [ ] **E2. Hướng dẫn tác vụ trên máy chủ, có phiên bản.** Prompt chuẩn hóa hiện nằm trong code cho cách gọi API, cần dùng chung một nguồn cho cả hai cách chạy.
- [ ] **E3. Nút tạo prompt.** Nút có ở nơi làm việc: trang lô trước, rồi danh sách mục và tiêu chí chưa có testcase ở các giai đoạn sau. Prompt ngắn, chỉ nêu tác vụ và mã; không chứa token hay nội dung tài liệu.
  - Claude Code và ứng dụng ChatGPT (Codex) có đường dẫn mở kèm prompt điền sẵn, người dùng tự bấm gửi. Luôn có nút sao chép cho trường hợp còn lại.
- [ ] **E4. Gói cài đặt một lần** gồm kết nối MCP và các skill, theo cách của từng công cụ. Token không nằm trong gói.
- [ ] **E5. Tự kiểm phiên bản.** Agent báo phiên bản skill khi nhận việc. Quá cũ thì máy chủ từ chối kèm lệnh cập nhật; mỗi kết quả ghi lại phiên bản skill, phiên bản hướng dẫn và tên công cụ.
- [ ] **E8. Chống chỉ dẫn lạ trong tài liệu.** Tài liệu tải lên có thể chứa câu ra lệnh cho agent, mà agent chạy trên máy người dùng với quyền của họ. Nội dung tài liệu phải được đánh dấu là dữ liệu, và skill của hệ thống chỉ dùng công cụ của SDLC Brain.
- [ ] **E11. Đặt tên skill có tiền tố riêng,** ví dụ `sdlc-chuan-hoa`, để không trùng với skill cá nhân. Thử trường hợp máy có sẵn nhiều skill riêng xem agent có chọn nhầm không.

### Bước 1.3. Kiểm chất lượng

- [ ] **D6. Chấm chất lượng bằng AI** chạy ở phiên riêng, không thấy quá trình trích. Kết quả luôn chỉ là cảnh báo, vì máy chủ không xác minh được agent dùng model nào.
- [ ] **E7. Bộ mẫu chuẩn và bảng công cụ đạt yêu cầu.** Chạy cùng tài liệu trên từng công cụ và model, so số mục đúng, bỏ sót và phải sửa mấy vòng. Trang cài đặt gợi ý công cụ đã đạt.

- [x] **M1. Sửa luật A06.** Quy tắc chưa gắn với tính năng là cảnh báo, không chặn; agent có bước gắn riêng và được phép bỏ qua. Xem ADR-0021.
- [ ] **M2. Quy định khi nào được viết tiêu chí từ nguồn ngắn.** Bản thử cho thấy số tiêu chí dao động từ 0 tới 3 tùy model.
- [x] **M3. Thử tài liệu dài và có mâu thuẫn** trước khi đưa cho người thật dùng. Kết quả ở `docs/thu-nghiem-agent-mcp.md`.
- [ ] **M4. Bước gộp cuối lô.** Đã chạy được với agent thật: gộp mục trùng, đóng câu hỏi đã có đáp án, bổ sung tiêu chí cho luồng chính. Còn hai việc:
  - Dòng tóm tắt trong danh sách tính năng ứng với nhiều chức năng ở đặc tả vẫn thành mục riêng.
  - Tính năng chỉ có tên ở tài liệu này nhưng được mô tả ở tài liệu khác chưa được bổ sung tiêu chí.
  - Xong khi: chạy lại bộ tài liệu thật, không còn tính năng trùng và tính năng nào có mô tả thì có tiêu chí luồng chính.
- [ ] **M5. Giảm báo động giả của guard.** Luật từ mơ hồ đã sửa: bỏ qua đoạn mã, chữ trên màn hình và cụm có nghĩa rõ. Còn hai việc:
  - Cảnh báo thiếu ngoại lệ, thiếu ngày hiệu lực gom thành một dòng cho cả lô.
  - Luật kiểm con số (T04) báo nhầm khi câu hỏi nhắc tới mã đoạn, ví dụ S-0602.
- [ ] **M6. Không bỏ tiêu chí âm thầm ở cách chạy bằng API.** Tiêu chí thiếu "Given" hoặc "Then" phải hiện trong danh sách bị loại. Cách chạy bằng agent đã sửa.
- [ ] **M7. Đọc đúng bảng dọc trong Word.** Bảng hai cột "tên trường | giá trị" đang bị đọc như bảng có dòng tiêu đề, nên câu trích lẫn tên trường.
- [ ] **M8. Tách quy tắc kỹ thuật khỏi nghiệp vụ** ở màn duyệt, để BA không phải đọc phần dành cho Tech lead.

### Bước 1.4. Duyệt vào kho

- [ ] **C1. Cấu hình kho đầy đủ theo dự án:** loại (GitHub hoặc GitLab), địa chỉ máy chủ, repo, nhánh gốc và token. Token được mã hóa và không bao giờ hiện lại.
  - Xong khi: hai dự án dùng hai repo ở hai máy chủ khác nhau cùng lúc.
- [ ] **C2. Chặn hai dự án trỏ chung một repo.** So sau khi chuẩn hóa địa chỉ, vì `Nhom/KB` và `nhom/kb.git` là một.
- [ ] **C3. Nút thử kết nối:** repo có tồn tại, nhánh gốc có commit, token đủ quyền ghi và mở MR.
- [ ] **C5. Duyệt và merge ngay trong ứng dụng.** Hiện ứng dụng chỉ mở được MR, chưa có lệnh merge. Cần màn xem thay đổi, nút duyệt, nút trả lại kèm lý do.
  - Xong khi: BA, Tech lead, Dev leader merge được (giai đoạn 1 dùng cờ ở A11); vai trò khác không thấy nút và API trả 403.
- [ ] **C6. Khóa đường merge thẳng trên Git.** Git không biết vai trò trong ứng dụng, nên ai có quyền ghi vào repo vẫn merge được. Bảo vệ nhánh gốc để chỉ token của ứng dụng merge được, và nút "Thử kết nối" cảnh báo nếu nhánh chưa được bảo vệ.
- [ ] **C7. Ghi người đề xuất và người duyệt vào MR.** Token là của dự án nên Git không biết ai trong ứng dụng đã bấm.
- [ ] **C8. Báo lỗi khi mở MR thất bại.** Hiện giao diện không báo gì.
- [ ] **C9. Tự cập nhật khi MR đổi trạng thái trên Git.** Hiện phải bấm "Cập nhật trạng thái". Merge thẳng trên Git thì đánh dấu là chưa duyệt trong ứng dụng.

### Bước 1.5. Đọc lại kho

- [ ] **F1. Đọc nội dung kho từ Git.** Hiện ứng dụng chỉ đọc tên file để tránh trùng mã, không đọc nội dung mục đã merge.
- [ ] **F2. Tra cứu và đọc tài liệu.** Tìm theo mã hoặc từ khóa, xem Markdown trực quan, mã nguồn hoặc song song, bấm từ mục về đúng đoạn gốc.
- [ ] **F3. Thay thế mục cũ.** Tài liệu mới đổi quy tắc đã merge thì tạo mục mới có `supersedes` trỏ về mục cũ. Agent và người đọc thấy bản đang hiệu lực.

## Giai đoạn 2: Tài khoản và phân quyền đầy đủ

**Mục tiêu:** Mở cho cả công ty: mỗi người chỉ thấy dự án của mình và làm đúng vai trò.

**Xong giai đoạn khi:** Người ngoài dự án không thấy gì của dự án đó, kể cả khi đoán đúng địa chỉ. Quản trị làm mọi việc trên giao diện.

- [ ] **A7. Thành viên và vai trò theo dự án.** Một người có thể có nhiều vai trò, khác nhau ở mỗi dự án. Tài khoản mới chưa thấy dự án nào cho tới khi được thêm vào. Bảng quyền trong bản mô phỏng là điểm xuất phát: 8 vai trò có sẵn, thêm **Dev leader**.
- [ ] **A8. Kiểm quyền ở mọi API.** Trong 34 API, 29 cái đòi đăng nhập nhưng không kiểm quyền theo dự án.
  - Xong khi: người ngoài dự án nhận 404 ở mọi API của dự án, lô, tài liệu và luồng tiến độ; có test quét toàn bộ danh sách API để không sót.
- [ ] **A9. Màn quản lý** tài khoản (quản trị hệ thống) và thành viên dự án (quản trị dự án).
- [ ] **A10. Chuyển dữ liệu cũ.** `created_by`, `uploaded_by` và nhật ký đang lưu tên dạng chữ, cần nối về tài khoản mới.
- [ ] **B8. Cho "chỉ dùng AI nội bộ" của dự án có tác dụng.** Đang lưu mà không nơi nào đọc. Khóa API gửi dữ liệu ra ngoài thì không được chạy ở dự án này. Với agent của người dùng, máy chủ không biết model chạy ở đâu nên mặc định tắt "Chạy bằng agent của tôi" ở dự án này.
- [ ] **C4. Chỉ quản trị dự án sửa cấu hình kho.** Hiện ai đăng nhập cũng sửa được.
- [ ] **F4. Khung giao diện mới và "Việc của tôi".** Mỗi vai trò mở ra thấy việc đang chờ mình.
- [ ] **E9. Góp ý skill và rule.** Nút "Góp ý" ở chỗ người dùng gặp vấn đề (kết quả bị trả lại, cảnh báo sai), tự kèm mã lô, tên rule và phiên bản. Quản trị thấy danh sách, trả lời chấp nhận hoặc từ chối kèm lý do.
- [ ] **E10. Quản trị sửa và phát hành.** Bản nháp, chạy thử trên bộ mẫu chuẩn (E7), so với bản đang dùng, rồi mới phát hành. Xem được lịch sử và quay lại bản cũ. Lô đang chạy dở giữ nguyên phiên bản lúc bắt đầu.

## Giai đoạn 3: Thiết kế

**Mục tiêu:** Tech lead đưa kiến trúc, sơ đồ và quyết định kỹ thuật vào kho, gắn với yêu cầu.

**Xong giai đoạn khi:** Một chức năng thật có đủ yêu cầu, sơ đồ và quyết định thiết kế liên kết với nhau.

- [ ] **T1. Loại mục cho thiết kế:** giải pháp (SOL), quyết định (DEC), module (MOD), kèm luật kiểm riêng.
- [ ] **T2. Sơ đồ trong kho:** kiến trúc, use case, activity, sequence, ER ở dạng Mermaid. Máy chủ kiểm sơ đồ vẽ được và trỏ tới mục có thật.
- [ ] **T3. Skill `sdlc-thiet-ke`:** từ yêu cầu đã duyệt, agent soạn sơ đồ và quyết định thiết kế nháp để Tech lead duyệt.
- [ ] **T4. Màn xem sơ đồ.** Đi từng bước, thấy phần vừa đổi sau mỗi lần merge.

## Giai đoạn 4: Lập trình

**Mục tiêu:** Agent của dev đọc đúng ngữ cảnh từ kho, và kho được cập nhật khi code đổi.

**Xong giai đoạn khi:** Dev làm xong một chức năng thật mà không phải tự chép yêu cầu vào prompt, và có một đề xuất sửa kho được duyệt.

- [ ] **G1. Gói ngữ cảnh cho một chức năng:** yêu cầu, tiêu chí, quy tắc, sơ đồ, câu hỏi còn mở. Agent của dev nhận qua MCP thay cho việc tự viết prompt.
- [ ] **G2. Skill `sdlc-doc-ngu-canh`:** đọc gói ngữ cảnh trước khi code. Còn câu hỏi chặn thì dừng để hỏi dev.
- [ ] **G3. Skill `sdlc-cap-nhat-kho`:** khi code đổi, agent tìm phần tri thức bị ảnh hưởng và soạn đề xuất sửa kho, đi qua cùng quy trình duyệt.
- [ ] **G4. Trang Chức năng:** gom yêu cầu, sơ đồ, testcase và đường dẫn code của một chức năng vào một chỗ.

## Giai đoạn 5: Kiểm thử

**Mục tiêu:** Tester sinh, duyệt và chạy testcase từ tiêu chí chấp nhận.

**Xong giai đoạn khi:** Mọi tiêu chí của một chức năng thật có testcase đã duyệt và có kết quả chạy.

- [ ] **E6. Skill `sdlc-sinh-testcase`:** sinh testcase từ tiêu chí chấp nhận. Kết quả là bản nháp, chỉ sinh cho phần mới hoặc đã đổi. Máy chủ kiểm mỗi testcase trỏ tới tiêu chí có thật và đủ điều kiện đầu, bước, kết quả.
- [ ] **H1. Bảng phủ kiểm thử:** tiêu chí nào chưa có testcase, testcase nào chưa duyệt.
- [ ] **H2. Xuất kịch bản chạy tự động** từ testcase đã duyệt: Playwright cho web, Maestro cho mobile. Agent của tester chạy trên máy họ.
- [ ] **H3. Nhận kết quả chạy** về ứng dụng: đạt hay lỗi, kèm bằng chứng. Agent chỉ nghi lỗi, tester xác nhận rồi mới ghi là lỗi.
- [ ] **H4. Báo testcase cần xem lại** khi tiêu chí hoặc quy tắc nó dựa vào đã đổi.

## Giai đoạn 6: Quản lý và mở rộng

**Mục tiêu:** PM theo dõi được dự án, ai cũng hỏi được kho, và có thêm cách chạy bằng khóa API.

**Xong giai đoạn khi:** PM trả lời được "đang kẹt ở đâu" mà không phải hỏi từng người.

- [ ] **P1. Tình trạng dự án cho PM:** câu hỏi đang chặn, phần chưa có testcase, đề xuất chờ duyệt, theo từng module.
- [ ] **P2. Hỏi đáp có trích dẫn.** Agent của người dùng trả lời từ kho, luôn kèm nguồn.
- [ ] **B1. Gắn cấu hình AI với từng người.** Gồm AI chuẩn hóa và AI kiểm chất lượng.
  - Xong khi: hai người đặt trùng tên cấu hình mà không đụng nhau; không ai xem hay sửa được cấu hình của người khác, kể cả quản trị.
- [ ] **B3. Lưu người bấm vào mỗi job.** Worker hiện chỉ nhận mã bài nộp nên không biết dùng AI của ai. Áp dụng cho tạo lô, trả lời câu hỏi, chạy lại và thẩm định. Đọc ảnh lúc tải lên dùng AI của người tải.
  - Xong khi: mỗi vòng của lô ghi rõ ai chạy, model nào và chi phí bao nhiêu.
- [ ] **B4. Chưa có AI thì chặn ngay ở giao diện.** Người chưa có khóa API vẫn chọn được "Chạy bằng agent của tôi". Chưa có cả hai thì nút bị khóa, kèm lý do và hướng dẫn cài. Tải file, dán ghi chú, xem và mở MR vẫn làm được.
  - Xong khi: API cũng từ chối trước khi tạo job. AI lỗi giữa chừng thì lô báo lỗi, không chuyển sang AI khác.
- [ ] **B5. Màn "AI của tôi"** thay màn Cài đặt AI hiện tại, mọi người đều dùng được. Thanh trạng thái hiện AI của chính người đang xem.
- [ ] **B6. Chặn địa chỉ máy chủ AI nguy hiểm.** Ai cũng nhập được địa chỉ nên máy chủ có thể bị lợi dụng để gọi vào mạng nội bộ. Quản trị đặt danh sách địa chỉ được phép, kiểm cả lúc lưu lẫn lúc gọi.
  - Lưu ý: máy chủ chung không gọi được Ollama trên laptop của người dùng.
- [ ] **B7. Sửa cache và thẩm định model.** Cả hai đang nhận diện theo tên cấu hình nên hai người đặt trùng tên và model có thể nhận nhầm kết quả của nhau. Khóa cần gồm loại kết nối, địa chỉ và model.
- [ ] **B9. Thêm Gemini vào danh sách nguồn AI** và rà lại mẫu cấu hình sẵn của Claude, OpenAI, Ollama.
- [ ] **B10. Bộ thử chung cho mọi nguồn AI:** trả lời thường, trả JSON đúng khuôn, đọc ảnh, báo đúng khi sai khóa, sai tên model, hết hạn mức.
  - Xong khi: chạy thật ít nhất một model của mỗi nguồn và ghi lại kết quả. Đến nay chưa nguồn nào có kết quả được ghi lại.

## Tham khảo: cách chạy bằng agent

**Vì sao máy chủ không dùng gói thuê bao của người dùng được:** Claude và Google cấm rõ. OpenAI không thấy câu cấm tương tự trong tài liệu đã đọc, nhưng khuyên dùng khóa API và coi file đăng nhập như mật khẩu.

| Gói | Không được | Được |
|---|---|---|
| Claude | Ứng dụng khác gửi yêu cầu qua gói của người dùng, hoặc giữ thông tin đăng nhập | Người dùng tự đăng nhập Claude Code nguyên bản bằng gói của mình |
| ChatGPT (Codex) | Chia sẻ file đăng nhập cho nơi khác, gồm cả máy chủ của ứng dụng | Người dùng tự chạy Codex trên máy bằng gói của mình |
| Google AI (Antigravity) | Dùng thông tin đăng nhập trong phần mềm khác, hoặc biến công cụ thành cổng gọi model | Chạy Antigravity nguyên bản, kết nối máy chủ MCP |

**Cách làm:** đảo chiều. Máy chủ không gọi AI, mà agent của người dùng kết nối vào ứng dụng qua MCP, nhận phần việc, làm bằng gói của họ rồi gửi kết quả về.

```mermaid
sequenceDiagram
  actor U as Người dùng
  participant A as Agent trên máy họ
  participant S as SDLC Brain
  U->>S: Tải tài liệu, chọn "Chạy bằng agent của tôi"
  U->>A: "Chuẩn hóa lô 12"
  A->>S: Nhận phần việc (đoạn tài liệu, hướng dẫn, khuôn JSON)
  A->>A: Trích mục tri thức bằng gói của người dùng
  A->>S: Gửi JSON
  S->>S: Kiểm trích dẫn, cấp mã, guard máy
  S-->>A: Lỗi cần sửa, tối đa 3 vòng
  S-->>U: Kết quả để đối chiếu
```

Phần kiểm trích dẫn, cấp mã và guard máy vẫn ở máy chủ như hiện nay, nên agent nào làm thì kết quả cũng bị kiểm như nhau. Ollama trên laptop cũng dùng được nếu agent của người dùng nối được với nó, vì máy chủ không phải gọi vào laptop.

Giới hạn: người dùng phải tự ra lệnh cho agent, ứng dụng không tự chạy ngầm bằng gói của họ. Google AI Pro và Ultra chỉ dành cho tài khoản Gmail cá nhân, tài khoản Google công ty cần gói khác. Đây là cách hiểu từ tài liệu công khai, không phải tư vấn pháp lý; nên xác nhận với từng hãng trước khi dùng rộng.

Dev và tester dùng cùng máy chủ MCP và token này để đọc tri thức khi code và kiểm thử.

## Tham khảo: prompt và skill

**Hai cách bắt đầu, cùng một kết quả:**

| Cách | Người dùng làm gì | Hệ thống đưa gì |
|---|---|---|
| Bấm nút trong ứng dụng | Bấm "Chạy bằng agent của tôi" | Prompt điền sẵn mã lô, mở thẳng agent nếu được, không thì sao chép |
| Chat với agent | Gõ tự nhiên, ví dụ "chuẩn hóa lô 12" | Skill đã cài tự nhận ra việc và làm đúng quy trình |

**Giữ chất lượng đều nhau bằng ba lớp:**

1. **Skill chỉ dẫn đường, hướng dẫn chi tiết nằm ở máy chủ.** Skill gọi máy chủ để lấy phần việc; hướng dẫn, khuôn JSON và ví dụ được gửi kèm phần việc đó. Sửa ở máy chủ là mọi người có ngay, không phải cài lại skill.
2. **Máy chủ kiểm mọi kết quả** theo cùng một bộ luật, dù bấm nút hay chat, dù dùng agent nào.
3. **Đo bằng bộ mẫu chuẩn** cho từng công cụ và model, để biết cái nào đạt.

Ba lớp này kéo kết quả lại gần nhau nhưng không làm giống hệt: model yếu vẫn bỏ sót nhiều hơn model mạnh.

**Skill chung và skill riêng:**

| | Skill, rule của công ty | Skill, rule riêng |
|---|---|---|
| Ai sửa | Chỉ quản trị | Chủ sở hữu |
| Nằm ở đâu | Phát hành từ SDLC Brain, có phiên bản | Máy của người dùng, ngoài SDLC Brain |
| Dùng khi | Làm việc với kho: chuẩn hóa tài liệu, sinh testcase, đề xuất sửa | Việc khác trong quá trình phát triển |
| Khi hai bên mâu thuẫn | Thắng, với mọi thứ gửi vào kho | Không làm thay đổi được luật kiểm của máy chủ |

File skill nằm trên máy người dùng nên về kỹ thuật họ vẫn sửa được, hệ thống không ngăn được điều đó. Chỗ bảo đảm là máy chủ: hướng dẫn chi tiết lấy từ máy chủ ở mỗi phần việc, và kết quả không đạt luật thì không vào kho.

Claude Code, Codex và Antigravity đều đọc chung định dạng skill mở ([Agent Skills](https://agentskills.io)), nên chỉ viết một bộ. Khác nhau ở chỗ đặt file và cách cài.

## Tham khảo: hai chuẩn kết nối AI bằng khóa API

| Nguồn | Chuẩn | Địa chỉ | Đã có trong ứng dụng |
|---|---|---|---|
| Claude | Anthropic Messages | `https://api.anthropic.com` | Có |
| Codex, OpenAI | OpenAI Chat Completions | `https://api.openai.com/v1` | Có |
| Gemini | OpenAI Chat Completions | `https://generativelanguage.googleapis.com/v1beta/openai/` | Nhập tay được, chưa có mẫu sẵn |
| Ollama | OpenAI Chat Completions | `http://<máy>:11434/v1` | Có |

Người dùng chỉ thấy tên nguồn, không cần biết tới chuẩn. Mỗi cấu hình gồm: nguồn, tên model, khóa, địa chỉ (điền sẵn theo nguồn). Phần nâng cao như cách trả JSON, đọc ảnh, đơn giá cũng điền sẵn.

Vì sao không gom về một chuẩn: Anthropic có lớp tương thích OpenAI nhưng ghi rõ là để thử và so sánh, không phải giải pháp lâu dài, và thiếu prompt caching.

Điều cần lưu ý (tra tài liệu chính thức ngày 2026-12-31, chưa chạy thử):

- **Hai chuẩn này cần khóa API,** không dùng được gói thuê bao. Khóa API tính tiền riêng.
- **Model chỉ có Responses API thì chưa dùng được.** Các model Codex đời cũ thuộc loại này. Model OpenAI hiện hành như `gpt-6.2-sol` hỗ trợ cả hai. Chỉ thêm chuẩn thứ ba khi thật sự cần.
- **Lớp tương thích OpenAI của Gemini còn ở giai đoạn beta.** Có người dùng báo lỗi với trường tùy chọn trong khuôn JSON, cần thử đúng khuôn của ứng dụng.
- **Ứng dụng đang gửi `max_tokens`.** Một số model OpenAI chỉ nhận `max_completion_tokens`, cần thử và sửa trong B10.

## Tài liệu phải sửa theo

- ADR mới thay ADR-0016 (đăng nhập GitHub) và một phần ADR-0014, ADR-0015 (cấu hình AI chung).
- `docs/ops.md`, `docs/security.md`, `docs/data-model.md`, `README.md`.
- Bản thiết kế deploy Oracle đang dựa vào GitHub OAuth và `KB_ADMINS`, cần sửa trước khi duyệt.

## Nguồn đã tra cho phần AI

- [Lớp tương thích OpenAI của Claude](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk)
- [Lớp tương thích OpenAI của Gemini](https://ai.google.dev/gemini-api/docs/openai)
- [Lớp tương thích OpenAI của Ollama](https://docs.ollama.com/api/openai-compatibility)
- [Model GPT-6.2 Sol và các endpoint hỗ trợ](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
- [Đăng nhập Codex: thuê bao và khóa API](https://developers.openai.com/codex/auth)
- [Điều khoản dùng gói Claude](https://code.claude.com/docs/en/legal-and-compliance)
- [Điều khoản Antigravity](https://antigravity.google/terms) và [câu hỏi thường gặp](https://antigravity.google/docs/faq)
- Kết nối MCP: [Claude Code](https://code.claude.com/docs/en/mcp), [Codex](https://developers.openai.com/codex/mcp), [Antigravity](https://antigravity.google/docs/mcp)
- Skill: [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills), [Antigravity](https://antigravity.google/docs/skills)
- Mở kèm prompt điền sẵn: [Claude Code](https://code.claude.com/docs/en/deep-links), [ứng dụng ChatGPT](https://developers.openai.com/codex/app/commands)
