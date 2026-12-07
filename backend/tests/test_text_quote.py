import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sdlc_brain.core.quote import verify_quote
from sdlc_brain.core.text import normalize, slugify

SEG = "Đơn trên 5 triệu thì phải trưởng phòng duyệt, kể cả đơn tạo vào cuối tuần."


def test_normalize_nfc_and_whitespace():
    nfd = unicodedata.normalize("NFD", "trưởng  phòng duyệt")
    assert normalize(nfd) == "trưởng phòng duyệt"


def test_normalize_curly_quotes_and_dashes():
    assert normalize("“đơn nóng” – gấp") == '"đơn nóng" - gấp'


@given(st.text())
def test_normalize_idempotent(s):
    assert normalize(normalize(s)) == normalize(s)


def test_exact_nfd_quote_against_nfc_segment():
    q = unicodedata.normalize("NFD", "phải trưởng phòng duyệt")
    assert verify_quote(q, SEG).kind == "exact"


def test_exact_with_curly_quotes():
    seg = 'Khách gọi đây là "đơn nóng" khi cần giao trong 4 giờ.'
    assert verify_quote("“đơn nóng” khi cần giao trong 4 giờ", seg).kind == "exact"


def test_fuzzy_one_word_changed():
    q = "Đơn trên 5 triệu thì phải trưởng phòng xét, kể cả đơn tạo vào cuối tuần."
    r = verify_quote(q, SEG)
    assert r.kind == "fuzzy" and r.score >= 0.9


def test_fabricated_quote_is_none():
    r = verify_quote("đơn của khách hợp đồng khung thì không cần duyệt", SEG)
    assert r.kind == "none"


def test_too_short_quote_rejected():
    assert verify_quote("đơn", SEG).kind == "too_short"


def test_scattered_words_do_not_pass():
    r = verify_quote("Đơn triệu phòng tuần cuối kể cả duyệt thì", SEG)
    assert r.kind == "none"


def test_quote_across_two_segments_rejected():
    a, b = "Khách chốt ngưỡng là 5 triệu đồng.", "Trưởng phòng là người duyệt đơn lớn."
    assert verify_quote("5 triệu đồng. Trưởng phòng là người duyệt", a).kind == "none"
    assert verify_quote("5 triệu đồng. Trưởng phòng là người duyệt", b).kind == "none"


@pytest.mark.parametrize(
    "text,slug",
    [
        ("Trưởng phòng", "truong-phong"),
        ("Đơn hàng", "don-hang"),
        ("   ", "item"),
        ("Order #1", "order-1"),
    ],
)
def test_slugify(text, slug):
    assert slugify(text) == slug
