import pytest
from sqlalchemy import select

from sdlc_brain.core.segment import segment_text
from sdlc_brain.db.cache import PgCache
from sdlc_brain.db.models import AuditEvent, Project, RawItem, RawSegment
from sdlc_brain.ingest import UploadRejected
from sdlc_brain.llm import Request, Response, Usage
from sdlc_brain.llm.budget import BudgetExceeded, Meter, MeteredProvider, cost_of
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.llm.profile import Pricing, Profile
from sdlc_brain.services.ingest import ingest_raw, load_segments, reassign_ids
from sdlc_brain.store import LocalRawStore

from .test_ingest import make_pdf

LIMIT = 1024 * 1024
NOTE = "# Duyệt đơn\n\n- [R] Đơn trên 5 triệu thì phải trưởng phòng duyệt\n- [?] Tính trước thuế?\n"


@pytest.fixture
def project(db):
    row = Project(name="demo")
    db.add(row)
    db.commit()
    return row


@pytest.fixture
def store(tmp_path):
    return LocalRawStore(tmp_path)


def upload(db, store, project, name, data):
    return ingest_raw(
        db, store, project_id=project.id, name=name, data=data, user="ba1", max_bytes=LIMIT
    )


def test_ingest_stores_raw_and_segments(db, store, project):
    raw = upload(db, store, project, "ghi-chu.md", NOTE.encode())
    db.commit()
    assert raw.parse_status == "ok" and raw.kind == "md"
    assert store.get(raw.storage_uri) == NOTE.encode()
    ids = db.execute(select(RawSegment.id).order_by(RawSegment.id)).scalars().all()
    assert ids[0] == "S-0001" and len(ids) >= 3
    audit = db.execute(select(AuditEvent)).scalars().one()
    assert audit.action == "raw.upload" and "Duyệt" not in str(audit.detail)


def test_same_content_is_deduplicated(db, store, project):
    first = upload(db, store, project, "a.md", NOTE.encode())
    db.commit()
    second = upload(db, store, project, "b.md", NOTE.encode())
    assert second.id == first.id
    assert db.execute(select(RawItem)).scalars().all() == [first]


def test_segment_ids_continue_across_uploads(db, store, project):
    upload(db, store, project, "a.md", NOTE.encode())
    db.commit()
    upload(db, store, project, "b.md", b"# Khac\n\n- noi dung khac biet\n")
    db.commit()
    ids = db.execute(select(RawSegment.id).order_by(RawSegment.id)).scalars().all()
    assert len(ids) == len(set(ids))
    assert db.get(Project, project.id).next_segment == len(ids) + 1


def test_scanned_pdf_without_text_marks_failed(db, store, project):
    raw = upload(db, store, project, "scan.pdf", make_pdf(""))
    assert raw.parse_status == "failed" and raw.parse_error


def test_rejects_bad_upload_before_storing(db, store, project):
    with pytest.raises(UploadRejected):
        upload(db, store, project, "../x.md", b"\x00\x01binary")
    assert db.execute(select(RawItem)).scalars().all() == []


def test_load_segments_returns_ranks(db, store, project):
    raw = upload(db, store, project, "ghi-chu.md", NOTE.encode())
    db.commit()
    segments, ranks = load_segments(db, [raw.id])
    assert ranks == {"ghi-chu.md": raw.source_rank}
    assert [s.id for s in segments] == sorted(s.id for s in segments)
    assert segments[0].raw == "ghi-chu.md"


def test_reassign_ids_keeps_text_and_order():
    segs = segment_text("a.md", NOTE)
    moved = reassign_ids(segs, 40)
    assert [s.id for s in moved][:2] == ["S-0040", "S-0041"]
    assert [s.text for s in moved] == [s.text for s in segs]


def test_pg_cache_roundtrip_and_idempotent_put(engine):
    cache = PgCache(engine)
    response = Response(text="{}", usage=Usage(input_tokens=3, output_tokens=2), model="m")
    assert cache.get("k-cache-test") is None
    cache.put("k-cache-test", response)
    cache.put("k-cache-test", response.model_copy(update={"text": "[]"}))
    assert cache.get("k-cache-test").text == "{}"


PRICING = Pricing(input_per_mtok=3.0, output_per_mtok=15.0)


def test_cost_of_uses_per_million_prices():
    usage = Usage(input_tokens=1_000_000, output_tokens=100_000)
    assert cost_of(usage, PRICING) == pytest.approx(4.5)


def metered(budget):
    profile = Profile(name="p", adapter="fake", model="m", pricing=PRICING)
    meter = Meter(budget_usd=budget)
    inner = FakeProvider(
        lambda r: "{}",
        profile=profile,
    )
    return MeteredProvider(inner, meter), meter


def test_meter_accumulates_and_blocks_after_budget():
    provider, meter = metered(0.0)
    with pytest.raises(BudgetExceeded):
        provider.complete(Request(system="s", user="u"))
    assert meter.warned and meter.calls == 0


def test_meter_counts_calls_and_cost():
    provider, meter = metered(None)
    provider.complete(Request(system="s", user="u"))
    provider.complete(Request(system="s", user="u2"))
    assert meter.calls == 2 and meter.usage.input_tokens == 2 and not meter.exceeded


def test_segments_keep_reading_order_past_four_digits(db, project, store):
    project.next_segment = 9998
    raw = upload(db, store, project, "dai.md", b"mot\n\nhai\n\nba\n\nbon\n")
    db.commit()
    segments, _ = load_segments(db, [raw.id])
    assert [s.id for s in segments] == ["S-9998", "S-9999", "S-10000", "S-10001"]
