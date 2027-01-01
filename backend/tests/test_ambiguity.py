import pytest

from sdlc_brain.guard import GuardConfig, run_machine
from sdlc_brain.guard.text_rules import ambiguous_terms

from .kbfixture import CFG, clean_context


def vague(text, quote=""):
    cfg = GuardConfig()
    return ambiguous_terms(text, cfg.ambiguity_terms(), cfg.ambiguity_allowed(), quote)


@pytest.mark.parametrize(
    "text",
    [
        'Hiển thị "Không tìm thấy mục phù hợp" và gợi ý "Mục chung"',
        "Hiển thị “Vui lòng chọn ngày phù hợp” khi bỏ trống",
        "Tiến trình nền dùng `SELECT ... FOR UPDATE`",
        'Bấm "Tạo nhanh" để mở màn tạo đơn',
        "Nhật ký gồm người đặt và khoảng thời gian",
        "Màn chính có nút tạo nhanh",
        "Email ứng với nhiều tài khoản thì người xử lý gắn tay",
        "Lịch làm việc nhiều ca",
        "Đính kèm nhiều nhất 10 tệp",
    ],
)
def test_clear_wording_is_not_reported(text):
    assert vague(text) == []


@pytest.mark.parametrize(
    ("text", "term"),
    [
        ("Đơn lớn phải được duyệt nhanh", "nhanh"),
        ('Hệ thống phản hồi "nhanh"', "nhanh"),
        ('Hệ thống phản hồi "nhanh chóng"', "nhanh"),
        ("Xử lý trong khoảng 5 ngày", "khoảng"),
        ("Chọn người xử lý phù hợp", "phù hợp"),
        ("Nhập sai nhiều lần thì khóa tài khoản", "nhiều lần"),
        ("Giữ nhật ký nhiều tháng", "nhiều tháng"),
        ("Phản hồi trong ... ngày", "..."),
        ("Gồm tên, số điện thoại, ...", "..."),
        ("Cho sửa trong một số ngày", "một số"),
        ('Hiện "Không có kết quả phù hợp" rồi chọn mục phù hợp', "phù hợp"),
        ("Trong khoảng thời gian chờ, xử lý khoảng 5 đơn", "khoảng"),
    ],
)
def test_vague_wording_is_still_reported(text, term):
    assert vague(text) == [term]


def test_code_and_messages_are_recognised_from_the_quote_when_the_text_drops_the_marks():
    assert vague("Dùng SELECT ... FOR UPDATE", "Dùng `SELECT ... FOR UPDATE` cho hàng đợi") == []
    assert vague(r"Nhận dạng ^/a(\?...)?$", r"Nhận dạng `^/a(\\?...)?$`") == []
    assert vague("Báo Không có mục phù hợp", 'Báo "Không có mục phù hợp"') == []
    assert vague("Duyệt nhanh", "`Khác` duyệt nhanh") == ["nhanh"]


def test_guard_uses_the_quote_of_the_rule():
    ctx = clean_context()
    said = ctx.rules[0].statement
    said.text, said.quote = "Dùng SELECT ... FOR UPDATE", "Dùng `SELECT ... FOR UPDATE`"
    assert "R02" not in [f.criterion for f in run_machine(ctx, CFG)]


def test_own_word_list_without_exceptions_still_works(tmp_path):
    path = tmp_path / "tu.yaml"
    path.write_text("terms: [nhiều]\n", encoding="utf-8")
    cfg = GuardConfig(ambiguity_file=str(path))
    assert cfg.ambiguity_allowed() == []
    assert ambiguous_terms("nhiều ca", cfg.ambiguity_terms(), cfg.ambiguity_allowed()) == ["nhiều"]
