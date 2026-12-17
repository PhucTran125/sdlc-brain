from sdlc_brain.core.segment import segment_text

TABLE = """## Bảng
| STT | Tên khóa | Khóa chính | Khóa phụ |
|---|---|---|---|
| 01 | pk_a | X |  |
| 03 | fk_a |  | X |
| 04 | ghi chú | a \\| b | |
"""


def rows(text: str) -> list[str]:
    return [s.text for s in segment_text("a.md", text) if s.kind == "table_row"]


def test_empty_cells_keep_column_labels():
    out = rows(TABLE)
    assert "Khóa chính: X" in out[1] and "Khóa phụ" not in out[1]
    assert "Khóa phụ: X" in out[2] and "Khóa chính" not in out[2]


def test_escaped_pipe_stays_in_one_cell():
    assert "Khóa chính: a | b" in rows(TABLE)[3]


def test_bold_header_labels_are_cleaned():
    out = rows("| **Hành động** | **Phản ứng** |\n|---|---|\n| | Hệ thống ghi |\n")
    assert out[1] == "Phản ứng: Hệ thống ghi"


def test_new_table_resets_header():
    out = rows("| A | B |\n|---|---|\n| 1 | 2 |\n\ntext\n\n| C | D |\n|---|---|\n| 3 | 4 |\n")
    assert out[-1] == "C: 3 | D: 4"


def test_mismatched_columns_fall_back_to_plain_join():
    out = rows("| A | B |\n|---|---|\n| 1 | 2 | 3 |\n")
    assert out[1] == "1 | 2 | 3"
