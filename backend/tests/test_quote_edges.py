import pytest

from sdlc_brain.core.quote import FUZZY_THRESHOLD, MIN_QUOTE_CHARS, _fuzzy_score, verify_quote

SEGMENT = "Đơn trên 5 triệu thì phải trưởng phòng duyệt"


def test_exact_has_full_score_and_too_short_zero():
    assert (verify_quote(SEGMENT, SEGMENT).kind, verify_quote(SEGMENT, SEGMENT).score) == (
        "exact",
        1.0,
    )
    short = verify_quote("Đơn trên", SEGMENT)
    assert (short.kind, short.score) == ("too_short", 0.0)


def test_min_chars_boundary_is_inclusive():
    segment = "x" * 40
    assert verify_quote("x" * MIN_QUOTE_CHARS, segment).kind == "exact"
    assert verify_quote("x" * (MIN_QUOTE_CHARS - 1), segment).kind == "too_short"


def test_fuzzy_threshold_boundary_is_inclusive():
    quote = "Đơn TRÊN 5 triệu thì PHẢI trưởng phòng duyệt"
    score = _fuzzy_score(quote.casefold().split(), SEGMENT.casefold().split())
    assert score == 1.0
    case_only = verify_quote(quote, SEGMENT)
    assert (case_only.kind, case_only.score) == ("fuzzy", 1.0)
    swapped = "Đơn trên 5 triệu thì phải phòng trưởng duyệt"
    ratio = _fuzzy_score(swapped.casefold().split(), SEGMENT.casefold().split())
    at_threshold = verify_quote(swapped, SEGMENT, fuzzy_threshold=ratio)
    assert at_threshold.kind == "fuzzy"
    above = verify_quote(swapped, SEGMENT, fuzzy_threshold=ratio + 1e-9)
    assert above.kind == "none"


def test_scores_are_rounded_to_three_decimals():
    quote = "Đơn trên 5 triệu thì phải phòng trưởng duyệt nhanh chóng ngay"
    fuzzy = verify_quote(quote, SEGMENT, fuzzy_threshold=0.0)
    miss = verify_quote(quote, SEGMENT)
    for result in (fuzzy, miss):
        assert result.score == round(result.score, 3) and 0 < result.score < 1
        assert len(str(result.score).split(".")[1]) <= 3


def test_none_keeps_numeric_score():
    result = verify_quote("hoàn toàn khác biệt với nguồn gốc", SEGMENT)
    assert result.kind == "none" and isinstance(result.score, float)


def test_fuzzy_score_edge_inputs():
    assert _fuzzy_score([], ["a"]) == 0.0
    assert _fuzzy_score(["a"], []) == 0.0
    assert _fuzzy_score([], []) == 0.0


@pytest.mark.parametrize(
    ("quote", "segment"),
    [
        ("alpha beta gamma delta", "alpha beta gamma delta epsilon zeta eta"),
        ("epsilon zeta eta theta", "alpha beta gamma delta epsilon zeta eta theta"),
    ],
)
def test_window_found_at_start_and_end(quote, segment):
    assert _fuzzy_score(quote.split(), segment.split()) == 1.0


def test_quote_with_one_extra_or_missing_word_still_scores_high():
    segment = ["một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười"]
    extra = ["một", "hai", "ba", "bốn", "xen", "năm", "sáu", "bảy", "tám", "chín", "mười"]
    missing = ["một", "hai", "ba", "năm", "sáu", "bảy", "tám", "chín", "mười"]
    assert _fuzzy_score(extra, segment) >= FUZZY_THRESHOLD
    assert _fuzzy_score(missing, segment) >= FUZZY_THRESHOLD


def test_single_word_quote_uses_window_of_one():
    assert _fuzzy_score(["duyệt"], ["phải", "trưởng", "phòng", "duyệt"]) == 1.0
    assert _fuzzy_score(["duyet"], ["phải", "trưởng", "phòng", "duyệt"]) < 1.0


WORDS = [f"w{n}" for n in range(30)]


def test_window_one_longer_than_quote_gives_best_score():
    quote = WORDS[5:15]
    quote.pop(4)
    expected = 2 * 9 / (9 + 10)
    assert _fuzzy_score(quote, WORDS) == pytest.approx(expected)


def test_window_one_shorter_than_quote_gives_best_score():
    quote = [*WORDS[5:15], "chen"]
    expected = 2 * 10 / (11 + 10)
    assert _fuzzy_score(quote, WORDS) == pytest.approx(expected)


def test_window_same_length_as_quote():
    quote = WORDS[5:15]
    assert _fuzzy_score(quote, WORDS) == 1.0
