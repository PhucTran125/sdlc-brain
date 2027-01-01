from __future__ import annotations

from dataclasses import dataclass

from .findings import FixBy, Severity


@dataclass(frozen=True)
class Criterion:
    id: str
    title: str
    severity: Severity
    fix_by: FixBy = "extractor"


CRITERIA: dict[str, Criterion] = {
    c.id: c
    for c in [
        Criterion("S01", "Frontmatter đủ trường bắt buộc theo loại", "blocker"),
        Criterion("S02", "Id đúng mẫu và duy nhất toàn kho", "blocker"),
        Criterion("S03", "status chỉ là draft", "blocker"),
        Criterion("S04", "Tham chiếu trỏ tới id có thật", "blocker"),
        Criterion("S06", "Tên file khớp id và thư mục theo loại", "warning"),
        Criterion("S07", "Ngày theo ISO 8601 và effective_from <= effective_to", "blocker"),
        Criterion("T01", "Mỗi mục có ít nhất một nguồn tồn tại", "blocker"),
        Criterion("T02", "Quote xuất hiện trong đoạn nguồn", "blocker"),
        Criterion("T04", "Con số trong mục có trong nguồn được trích dẫn", "blocker"),
        Criterion("T06", "Mọi dòng [R] và [!] được ánh xạ tới một mục", "blocker"),
        Criterion("T07", "Mỗi [?] có một Q tương ứng", "blocker"),
        Criterion("R02", "Không dùng từ mơ hồ", "blocker", "ba"),
        Criterion("R06", "RULE có ngoại lệ hoặc ghi rõ không có", "warning"),
        Criterion("R07", "RULE có effective_from", "warning", "ba"),
        Criterion("R10", "FEAT nhỏ: không quá số AC cho phép", "warning"),
        Criterion("R11", "User story đủ ba vế và vai trò là ACT đã có", "warning"),
        Criterion("A01", "Mỗi FEAT có ít nhất một AC", "blocker"),
        Criterion("A02", "AC đủ Given, When, Then", "blocker"),
        Criterion("A04", "AC có dữ liệu cụ thể", "warning", "ba"),
        Criterion("A05", "Mỗi FEAT có ít nhất một AC âm", "warning"),
        Criterion("A06", "RULE nghiệp vụ gắn với AC hoặc FEAT", "warning", "ba"),
        Criterion("A08", "Mỗi AC có ít nhất một TC covers", "blocker"),
        Criterion("A09", "TC covers trỏ tới AC có thật, không mồ côi", "blocker"),
        Criterion("A11", "TC đủ điều kiện đầu, bước, kết quả", "blocker"),
        Criterion("A13", "FEAT ở backlog chưa có AC", "warning", "ba"),
        Criterion("K01", "Không còn Q chặn đang mở", "blocker", "ba"),
        Criterion("K02", "Q chặn có asked_to", "warning", "ba"),
        Criterion("K08", "MR không quá số mục cho phép", "warning"),
        Criterion("T03", "Mục chỉ nói điều quote hỗ trợ", "blocker"),
        Criterion("T05", "Điều suy luận phải đánh dấu hoặc thành Q", "blocker"),
        Criterion("R01", "RULE nguyên tử: một mệnh đề", "blocker"),
        Criterion("R04", "Chủ thể hành động rõ", "warning"),
        Criterion("A03", "Vế Then quan sát được và kiểm thử được", "blocker"),
        Criterion("A07", "Các AC trong cùng FEAT không mâu thuẫn", "blocker"),
        Criterion("A10", "Kết quả TC khớp vế Then của AC", "blocker"),
        Criterion("A12", "Ngưỡng có TC biên", "warning"),
        Criterion("K03", "Không mâu thuẫn giữa các nguồn hoặc với mục đã có", "blocker", "ba"),
        Criterion("P01", "Không có chỉ thị nhúng trong nội dung", "blocker"),
        Criterion("P02", "Không chứa bí mật hoặc dữ liệu cá nhân", "blocker"),
    ]
}
