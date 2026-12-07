import json
from pathlib import Path

from sdlc_brain.llm import Request
from sdlc_brain.llm.fake import FakeProvider
from sdlc_brain.services.providers import Providers

SAMPLES = Path(__file__).parents[2] / "samples" / "synthetic"


def scripted(blocking=False, bad_quote=False, guard_findings=None):
    entries = json.loads((SAMPLES / "replay.json").read_text(encoding="utf-8"))

    def respond(request: Request) -> str:
        if "lượt SỬA" in request.user:
            return json.dumps({"items": []})
        for entry in entries:
            if entry["when"] in request.user:
                reply = json.loads(json.dumps(entry["response"]))
                if "loại Q" in entry["when"]:
                    reply["items"][0]["blocking"] = blocking
                if "loại RULE" in entry["when"] and bad_quote:
                    reply["items"][0]["statement"]["quote"] = "câu hoàn toàn bịa đặt trong nguồn"
                return json.dumps(reply, ensure_ascii=False)
        raise AssertionError(request.user)

    extractor = FakeProvider(respond)
    guard = FakeProvider(lambda r: json.dumps({"findings": guard_findings or []}))
    return lambda meter: Providers(extractor, guard)
