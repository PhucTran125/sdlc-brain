from sdlc_brain.ingest import source_rank

DECIDED = "[Đã chốt] a\n[Đã chốt] b\n[đã chốt hành vi] c\n"


def test_decision_text_gets_rank_zero():
    assert source_rank("x.md", "md", DECIDED) == 0


def test_decision_filename_gets_rank_zero():
    assert source_rank("04-danh-gia-trich.md", "md", "") == 0


def test_few_labels_keep_type_rank():
    assert source_rank("x.md", "md", "[Đã chốt] một mình") == 3


def test_structured_and_images_never_promoted():
    assert source_rank("danh-gia.yaml", "yaml", DECIDED) == 2
    assert source_rank("danh-gia.png", "image") == 5


def test_default_without_text_unchanged():
    assert source_rank("a.docx") == 4 and source_rank("n.md", "note") == 1
