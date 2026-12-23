import base64
import io
import json
import zipfile

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from sdlc_brain.ingest import NeedsVision, UploadRejected, read_bytes, validate_upload
from sdlc_brain.ingest.pdf import NoTextLayer, pdf_segments
from sdlc_brain.ingest.validate import safe_name
from sdlc_brain.llm import ConfigError, FakeProvider, Profile
from sdlc_brain.store import LocalRawStore

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
LIMIT = 1024 * 1024


def make_docx():
    doc = Document()
    doc.add_heading("Quy tắc duyệt đơn", level=1)
    doc.add_paragraph("Đơn trên 5 triệu thì phải trưởng phòng duyệt.")
    doc.add_paragraph("Nhân viên không được tự duyệt", style="List Bullet")
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Vai trò"
    table.rows[0].cells[1].text = "Quyền"
    table.rows[1].cells[0].text = "Trưởng phòng"
    table.rows[1].cells[1].text = "Duyệt đơn"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_pdf(text):
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def zip_with(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


# ---- validate_upload ----
def test_accepts_supported_kinds():
    assert validate_upload("a.md", b"# x", LIMIT).kind == "md"
    assert validate_upload("a.txt", b"x", LIMIT).kind == "txt"
    assert validate_upload("a.json", b'{"a": 1}', LIMIT).kind == "json"
    assert validate_upload("a.yaml", b"a: 1\n", LIMIT).kind == "yaml"
    assert validate_upload("a.docx", make_docx(), LIMIT).kind == "docx"
    assert validate_upload("a.pdf", make_pdf("xin chao"), LIMIT).kind == "pdf"
    assert validate_upload("a.png", PNG, LIMIT).kind == "image"


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("a.md", b"", "empty"),
        ("a.md", b"x" * (LIMIT + 1), "too_large"),
        ("a.md", b"abc\x00def", "binary"),
        ("a.md", "xin chào".encode("utf-16"), "binary"),
        ("a.json", b"{khong hop le", "invalid"),
        ("a.yaml", b"a: [1, 2", "invalid"),
        ("a.pdf", b"khong phai pdf", "mismatch"),
        ("a.docx", b"%PDF-1.4 ...", "mismatch"),
        ("a.md", b"%PDF-1.4 ...", "mismatch"),
        ("a.exe", b"MZ text", "mismatch"),
        ("..", b"x", "bad_name"),
    ],
)
def test_rejects_bad_uploads(name, data, code):
    with pytest.raises(UploadRejected) as exc:
        validate_upload(name, data, LIMIT)
    assert exc.value.code == code


def test_rejects_zip_bomb_and_traversal_and_foreign_zip():
    bomb = zip_with(
        {"word/document.xml": b"0" * (60 * 1024 * 1024), "[Content_Types].xml": b"<x/>"}
    )
    with pytest.raises(UploadRejected) as e1:
        validate_upload("a.docx", bomb, 100 * 1024 * 1024)
    assert e1.value.code == "zip_bomb"
    with pytest.raises(UploadRejected) as e2:
        validate_upload("a.docx", zip_with({"../../etc/passwd": b"x"}), LIMIT)
    assert e2.value.code == "path_traversal"
    with pytest.raises(UploadRejected) as e3:
        validate_upload("a.docx", zip_with({"readme.txt": b"x"}), LIMIT)
    assert e3.value.code == "unsupported"
    with pytest.raises(UploadRejected) as e4:
        validate_upload("a.docx", b"PK\x03\x04 hong", LIMIT)
    assert e4.value.code == "bad_zip"


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\ba\\Báo cáo.docx", "Báo cáo.docx"),
        ("a;rm -rf.md", "a_rm -rf.md"),
        ("  .hidden.md ", "hidden.md"),
    ],
)
def test_safe_name(raw, clean):
    assert safe_name(raw) == clean


def test_hash_is_content_hash():
    a = validate_upload("a.md", b"noi dung", LIMIT)
    b = validate_upload("b.md", b"noi dung", LIMIT)
    assert a.sha256 == b.sha256 and len(a.sha256) == 64


# ---- readers ----
def test_docx_keeps_headings_lists_and_tables():
    segs = read_bytes("docx", "q.docx", make_docx())
    kinds = [s.kind for s in segs]
    assert kinds[0] == "heading" and "list_item" in kinds and "table_row" in kinds
    assert any("Trưởng phòng" in s.text and "Duyệt đơn" in s.text for s in segs)
    assert segs[-1].heading_path == ["Quy tắc duyệt đơn"]


def test_pdf_pages_and_loc():
    segs = pdf_segments("a.pdf", make_pdf("Don tren 5 trieu"), start=7)
    assert segs[0].id == "S-0007" and segs[0].loc == "trang 1"
    assert "5 trieu" in segs[0].text


def test_pdf_without_text_layer():
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(buf)
    with pytest.raises(NoTextLayer):
        pdf_segments("a.pdf", buf.getvalue(), 1)


OPENAPI = """openapi: 3.0.3
info:
  title: Helpdesk API
  description: |
    - Xác thực: Bearer token
    - Phân trang: page_size 10, 20, 50
paths:
  /tickets:
    post:
      summary: Tạo ticket
      operationId: createTicket
      tags: [ticket, create]
    get:
      summary: Danh sách ticket
"""


def test_openapi_segments_are_structured_with_lines():
    segs = read_bytes("yaml", "api.yaml", OPENAPI.encode())
    texts = [s.text for s in segs]
    assert any(
        "api.yaml › paths › /tickets › post: summary: Tạo ticket; operationId: createTicket" in t
        for t in texts
    )
    assert any(t.endswith("Xác thực: Bearer token") for t in texts)
    post = next(s for s in segs if "createTicket" in s.text)
    assert post.loc.startswith("dòng") and post.line_start >= 10


def test_json_segments():
    segs = read_bytes("json", "a.json", json.dumps({"a": {"b": 1}, "c": [1, 2]}).encode())
    assert [s.text for s in segs] == ["a.json › a: b: 1", "a.json › c: 1, 2"]


def test_image_needs_vision_and_uses_provider_text():
    with pytest.raises(NeedsVision):
        read_bytes("image", "a.png", PNG)
    vision = Profile(
        name="v",
        adapter="fake",
        model="f",
        data_leaves_premises=False,
        capabilities={"vision": True},
    )
    provider = FakeProvider(["# Sơ đồ\n- A → B\n"], vision)
    segs = read_bytes("image", "a.png", PNG, vision=provider)
    assert [s.text for s in segs] == ["Sơ đồ", "A → B"]
    sent = provider.calls[0].images[0]
    assert sent.media_type == "image/png" and base64.b64decode(sent.data_b64) == PNG


def test_vision_disabled_profile_rejects_images():
    provider = FakeProvider(["x"])
    with pytest.raises(ConfigError):
        read_bytes("image", "a.png", PNG, vision=provider)


# ---- store ----
def test_store_roundtrip_dedup_and_traversal(tmp_path):
    store = LocalRawStore(tmp_path)
    sha = "a" * 64
    uri = store.put(sha, b"abc")
    assert store.put(sha, b"khac") == uri and store.get(uri) == b"abc"
    with pytest.raises(ValueError):
        store.put("../../etc/passwd", b"x")
    with pytest.raises(ValueError):
        store.get("local:../../etc/passwd")
    with pytest.raises(ValueError):
        store.get("s3:abc")
