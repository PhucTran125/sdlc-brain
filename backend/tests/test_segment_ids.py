from sdlc_brain.core.ids import IdAllocator
from sdlc_brain.core.segment import segment_text

DOC = """---
raw_id: RAW-1
---

# Buổi thu thập

## 6. Quy tắc
- [R] Đơn trên 5 triệu phải trưởng phòng duyệt
  - tiếp tục dòng sau
Đây là một đoạn
nhiều dòng.

| Vai trò | Mô tả |
|---|---|
| Trưởng phòng | Duyệt đơn |
"""


def test_segments_kinds_and_ids():
    segs = segment_text("raw/a.md", DOC)
    assert [s.id for s in segs] == [f"S-{i:04d}" for i in range(1, len(segs) + 1)]
    kinds = [s.kind for s in segs]
    assert kinds[0] == "frontmatter"
    assert "heading" in kinds and "list_item" in kinds and "table_row" in kinds
    assert not any(s.text.startswith("---") for s in segs if s.kind == "table_row")


def test_heading_path_and_loc():
    segs = segment_text("raw/a.md", DOC)
    rule = next(s for s in segs if "[R]" in s.text)
    assert rule.heading_path == ["Buổi thu thập", "6. Quy tắc"]
    assert rule.line_start == rule.line_end


def test_multiline_paragraph_joined():
    segs = segment_text("raw/a.md", DOC)
    para = next(s for s in segs if s.kind == "paragraph")
    assert para.text == "Đây là một đoạn nhiều dòng."
    assert para.line_end == para.line_start + 1


def test_start_offset_for_multi_file_batch():
    segs = segment_text("raw/b.md", "Một dòng.\n", start=41)
    assert segs[0].id == "S-0041"


def test_empty_text():
    assert segment_text("raw/x.md", "\n\n") == []


def test_allocator_numeric_and_slug_and_existing():
    a = IdAllocator(existing=["RULE-0007", "ACT-truong-phong"])
    assert a.allocate("RULE") == "RULE-0008"
    assert a.allocate("FEAT") == "FEAT-0001"
    assert a.allocate("ACT", "Trưởng phòng") == "ACT-truong-phong-2"
    assert a.allocate("ENT", "Order") == "ENT-order"
    assert IdAllocator.ac_id("FEAT-0003", 2) == "AC-FEAT-0003-2"
