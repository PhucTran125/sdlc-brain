import asyncio
import json
from pathlib import Path

from mcp import Client

from sdlc_brain.agent.server import build_server
from sdlc_brain.agent.work import WorkSession
from sdlc_brain.guard import load_guard_config
from sdlc_brain.ingest import read_bytes

from .test_agent_work import NAME, SAMPLES, answer

KIT = Path(__file__).parents[2] / "agent-kit"


def make_server():
    segments = read_bytes("md", NAME, (SAMPLES / NAME).read_bytes(), start=1)
    lot = WorkSession(segments, {NAME: 3}, load_guard_config(None))
    return build_server({1: lot}, {1: "Duyệt đơn hàng"}), lot


def content(result):
    return json.loads(result.content[0].text)


def test_agent_works_through_the_lot_over_mcp():
    server, lot = make_server()

    async def go():
        async with Client(server) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            assert tools == {"xem_lo", "nhan_viec", "gui_ket_qua"}
            lots = content(await client.call_tool("xem_lo", {}))
            assert lots["lo"][0] == {"lo": 1, "ten": "Duyệt đơn hàng", "trang_thai": "dang_lam"}
            reply = content(await client.call_tool("nhan_viec", {"lo": 1}))
            while reply["trang_thai"] == "dang_lam":
                step = reply["phan_viec"]
                args = {"lo": 1, "buoc": step["buoc"], "ket_qua": answer(step)}
                reply = content(await client.call_tool("gui_ket_qua", args))
            return reply

    done = asyncio.run(go())
    assert done["tom_tat"]["ket_luan"] == "Đạt, có cảnh báo"
    assert len(lot.result.files) == 9


def test_unknown_lot_is_explained():
    server, _ = make_server()

    async def go():
        async with Client(server) as client:
            return content(await client.call_tool("nhan_viec", {"lo": 9}))

    assert "không có lô 9" in asyncio.run(go())["loi"]


def test_skill_names_only_tools_that_exist():
    text = (KIT / "skills" / "sdlc-chuan-hoa" / "SKILL.md").read_text(encoding="utf-8")
    front, body = text.split("---\n")[1:3]
    assert "name: sdlc-chuan-hoa" in front and "description:" in front
    for tool in ("xem_lo", "nhan_viec", "gui_ket_qua"):
        assert f"`{tool}`" in body
