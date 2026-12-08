import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel

from sdlc_brain.core.models import ExtractionResult, Rule
from sdlc_brain.llm import (
    CachedProvider,
    ConfigError,
    FakeProvider,
    FileCache,
    InvalidOutputError,
    LLMConfig,
    LLMError,
    Message,
    Profile,
    Request,
    build_provider,
    complete_model,
    extract_json,
    load_config,
    strict_schema,
)
from sdlc_brain.llm.anthropic_adapter import AnthropicProvider
from sdlc_brain.llm.openai_compatible import OpenAICompatibleProvider

CONFIG = Path(__file__).parents[2] / "config" / "llm.yaml"


class Out(BaseModel):
    title: str
    n: int


def req(**kw):
    return Request(system="sys", user="usr", **kw)


def test_strict_schema_flat_and_keeps_title_field():
    s = strict_schema(Rule)
    assert "$defs" not in s and "$ref" not in json.dumps(s)
    assert s["additionalProperties"] is False
    assert "title" in s["properties"]
    assert s["properties"]["statement"]["additionalProperties"] is False


def test_strict_schema_rejects_recursion():
    class Node(BaseModel):
        child: "Node | None" = None

    Node.model_rebuild()
    with pytest.raises(ConfigError):
        strict_schema(Node)


def test_strict_schema_union_extraction_result_builds():
    s = strict_schema(ExtractionResult)
    assert s["type"] == "object"


def test_extract_json_variants():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('<think>nghĩ...</think>{"a": 1}') == {"a": 1}
    assert extract_json('Đây là kết quả: {"a": 1} hết') == {"a": 1}
    with pytest.raises(ValueError):
        extract_json("không phải json")


def test_complete_model_valid_first_try():
    p = FakeProvider(['{"title": "x", "n": 1}'])
    out, usage, repairs = complete_model(p, req(), Out)
    assert out == Out(title="x", n=1) and repairs == 0 and usage.input_tokens == 1
    assert p.calls[0].schema_["additionalProperties"] is False


def test_complete_model_repairs_with_error_message():
    p = FakeProvider(["không phải json", '{"title": "x", "n": "abc"}', '{"title": "x", "n": 2}'])
    out, usage, repairs = complete_model(p, req(), Out)
    assert out.n == 2 and repairs == 2 and usage.input_tokens == 3
    last = p.calls[-1]
    assert [m.role for m in last.followups] == ["assistant", "user"]
    assert "Lỗi" in last.followups[1].text


def test_complete_model_fails_after_two_repairs():
    p = FakeProvider(["xấu", "xấu", "xấu"])
    with pytest.raises(InvalidOutputError) as ei:
        complete_model(p, req(), Out)
    assert ei.value.raw == "xấu" and len(p.calls) == 3


def test_sample_config_loads_and_roles_resolve():
    cfg = load_config(CONFIG)
    assert cfg.profile_for("extractor").model == "claude-sonnet-5-5"
    assert cfg.profile_for("guard_llm").model == "claude-opus-5-5"
    assert cfg.profiles["claude-sonnet"].capabilities.sampling_params is False


def test_local_only_rejects_cloud_profile():
    cfg = load_config(CONFIG)
    cfg.policy.local_only = True
    with pytest.raises(ConfigError, match="local_only"):
        cfg.profile_for("extractor")
    with pytest.raises(ConfigError):
        build_provider(cfg.profiles["claude-sonnet"], cfg)
    with pytest.raises(ConfigError):
        cfg.validate_all()


def test_local_only_allows_local_profile():
    cfg = load_config(CONFIG)
    cfg.policy.local_only = True
    cfg.roles["extractor"] = "local-vllm"
    assert cfg.profile_for("extractor").name == "local-vllm"


def test_role_pointing_to_missing_profile_fails():
    with pytest.raises(ValueError):
        LLMConfig(profiles={}, roles={"extractor": "nope"})


def test_openai_profile_needs_base_url():
    with pytest.raises(ValueError):
        Profile(adapter="openai_compatible", model="m")


def test_sampling_param_rejected_when_not_supported():
    p = FakeProvider(["{}"])
    with pytest.raises(ConfigError, match="sampling_params"):
        p.complete(req(temperature=0.0))


def test_load_config_bad_file(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text("profiles: 3")
    with pytest.raises(ConfigError):
        load_config(f)


def oa_profile(structured="native_schema", **kw):
    return Profile(
        name="local",
        adapter="openai_compatible",
        model="m1",
        base_url="http://llm.local/v1",
        data_leaves_premises=False,
        capabilities={"structured_output": structured, "sampling_params": True},
        **kw,
    )


def mock_transport(handler):
    return httpx.MockTransport(handler)


def ok_body(content, finish="stop"):
    return {
        "model": "m1",
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }


def test_openai_native_schema_request_and_usage():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=ok_body('{"title": "x", "n": 1}'))

    p = OpenAICompatibleProvider(oa_profile(), transport=mock_transport(handler))
    out, usage, _ = complete_model(p, req(cache_prefix="TEMPLATE"), Out)
    assert out.n == 1 and usage.input_tokens == 10 and usage.output_tokens == 5
    assert seen["url"] == "http://llm.local/v1/chat/completions"
    b = seen["body"]
    assert b["response_format"]["type"] == "json_schema"
    assert b["messages"][0]["content"].endswith("TEMPLATE")
    assert "temperature" not in b


@pytest.mark.parametrize("mode,has_format", [("json_mode", True), ("none", False)])
def test_openai_fallback_modes_put_schema_in_prompt(mode, has_format):
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200, json=ok_body('<think>hmm</think>```json\n{"title": "x", "n": 1}\n```')
        )

    p = OpenAICompatibleProvider(oa_profile(mode), transport=mock_transport(handler))
    out, _, _ = complete_model(p, req(), Out)
    assert out.title == "x"
    b = seen["body"]
    assert ("response_format" in b) is has_format
    assert "JSON schema" in b["messages"][1]["content"]


def test_openai_http_error_and_truncation():
    p = OpenAICompatibleProvider(
        oa_profile(), transport=mock_transport(lambda r: httpx.Response(500, text="boom"))
    )
    with pytest.raises(LLMError, match="HTTP 500"):
        p.complete(req())
    p2 = OpenAICompatibleProvider(
        oa_profile(),
        transport=mock_transport(lambda r: httpx.Response(200, json=ok_body("{", "length"))),
    )
    with pytest.raises(LLMError, match="max_tokens"):
        p2.complete(req())


def test_openai_missing_api_key_env(monkeypatch):
    monkeypatch.delenv("MY_KEY", raising=False)
    with pytest.raises(ConfigError, match="MY_KEY"):
        OpenAICompatibleProvider(oa_profile(api_key_env="MY_KEY"))


def test_openai_sends_bearer_from_env(monkeypatch):
    monkeypatch.setenv("MY_KEY", "s3cret")
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json=ok_body("ok"))

    OpenAICompatibleProvider(
        oa_profile(api_key_env="MY_KEY"), transport=mock_transport(handler)
    ).complete(req())
    assert seen["auth"] == "Bearer s3cret"


class FakeMessages:
    def __init__(self, msg):
        self.msg, self.kwargs = msg, None

    def create(self, **kw):
        self.kwargs = kw
        return self.msg


def fake_msg(text="{}", stop="end_turn"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop,
        stop_details=SimpleNamespace(category="cyber"),
        model="claude-sonnet-5-5",
        usage=SimpleNamespace(
            input_tokens=7,
            output_tokens=3,
            cache_read_input_tokens=100,
            cache_creation_input_tokens=50,
        ),
    )


def anth(profile_kw=None, msg=None):
    prof = Profile(
        name="c",
        adapter="anthropic",
        model="claude-sonnet-5-5",
        capabilities={"structured_output": "native_schema", "prompt_cache": "explicit"},
        **(profile_kw or {}),
    )
    m = FakeMessages(msg or fake_msg())
    client = SimpleNamespace(messages=m, beta=SimpleNamespace(messages=m))
    return AnthropicProvider(prof, client=client), m


def test_anthropic_request_shape_no_sampling_params():
    p, m = anth()
    resp = p.complete(req(cache_prefix="TPL", schema={"type": "object"}))
    k = m.kwargs
    assert k["model"] == "claude-sonnet-5-5"
    assert not ({"temperature", "top_p", "top_k", "thinking"} & set(k))
    assert k["system"][0]["cache_control"] == {"type": "ephemeral"}
    blocks = k["messages"][0]["content"]
    assert blocks[0]["text"] == "TPL" and "cache_control" in blocks[0]
    assert blocks[1]["text"] == "usr" and "cache_control" not in blocks[1]
    assert k["output_config"]["format"]["type"] == "json_schema"
    assert "betas" not in k
    assert resp.usage.cache_read_tokens == 100 and resp.usage.cache_write_tokens == 50


def test_anthropic_refusal_fallback_uses_beta_params():
    p, m = anth({"refusal_fallback": True})
    p.complete(req())
    assert m.kwargs["betas"] == ["server-side-fallback-2026-07-01"]
    assert m.kwargs["fallbacks"] == "default"


def test_anthropic_refusal_and_truncation_raise():
    p, _ = anth(msg=fake_msg(stop="refusal"))
    with pytest.raises(LLMError, match="từ chối.*cyber"):
        p.complete(req())
    p2, _ = anth(msg=fake_msg(stop="max_tokens"))
    with pytest.raises(LLMError, match="max_tokens"):
        p2.complete(req())


def test_anthropic_followups_and_sdk_error_wrapped():
    p, m = anth()
    p.complete(req(followups=[Message(role="assistant", text="a"), Message(role="user", text="b")]))
    assert [x["role"] for x in m.kwargs["messages"]] == ["user", "assistant", "user"]

    def boom(**kw):
        raise RuntimeError("net down")

    m.create = boom
    with pytest.raises(LLMError, match="net down"):
        p.complete(req())


def test_anthropic_temperature_rejected_by_default_profile():
    p, _ = anth()
    with pytest.raises(ConfigError):
        p.complete(req(temperature=0))


def test_cached_provider_reuses_result_and_keys_on_inputs(tmp_path):

    inner = FakeProvider(["một", "hai"])
    cached = CachedProvider(inner, FileCache(tmp_path), version="v1")
    first = cached.complete(req())
    again = cached.complete(req())
    other = cached.complete(Request(system="sys", user="khác"))
    assert (first.text, again.text, other.text) == ("một", "một", "hai")
    assert again.cached and again.usage.input_tokens == 0 and cached.hits == 1
    assert len(inner.calls) == 2


def test_cache_key_changes_with_version_and_model(tmp_path):

    shared = FileCache(tmp_path)
    CachedProvider(FakeProvider(["a"]), shared, version="v1").complete(req())
    inner = FakeProvider(["b"])
    assert CachedProvider(inner, shared, version="v2").complete(req()).text == "b"
    assert len(inner.calls) == 1


def test_openai_ping_uses_models_endpoint_and_maps_failures():
    calls = []

    def handler(request: httpx.Request):
        calls.append(request.url.path)
        return httpx.Response(200, json={"data": []})

    OpenAICompatibleProvider(oa_profile(), transport=mock_transport(handler)).ping()
    assert calls == ["/v1/models"]
    denied = OpenAICompatibleProvider(
        oa_profile(), transport=mock_transport(lambda r: httpx.Response(401))
    )
    with pytest.raises(LLMError, match="khóa API bị từ chối"):
        denied.ping()
    broken = OpenAICompatibleProvider(
        oa_profile(), transport=mock_transport(lambda r: httpx.Response(503))
    )
    with pytest.raises(LLMError, match="HTTP 503"):
        broken.ping()


def test_openai_ping_falls_back_to_completion_when_models_missing():
    seen = []

    def handler(request: httpx.Request):
        seen.append(request.url.path)
        if request.url.path.endswith("/models"):
            return httpx.Response(404)
        return httpx.Response(200, json=ok_body("ok"))

    OpenAICompatibleProvider(oa_profile(), transport=mock_transport(handler)).ping()
    assert seen == ["/v1/models", "/v1/chat/completions"]


def test_openai_ping_connection_error_is_llm_error():
    def handler(request: httpx.Request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError, match="lỗi kết nối"):
        OpenAICompatibleProvider(oa_profile(), transport=mock_transport(handler)).ping()


def test_anthropic_ping_lists_models_and_wraps_errors():
    state = {"fail": False, "timeout": None}

    class Models:
        def list(self, **kw):
            if state["fail"]:
                raise RuntimeError("401 bad key")
            return []

    class Client:
        def with_options(self, **kw):
            state["timeout"] = kw.get("timeout")
            return SimpleNamespace(models=Models())

    prof = Profile(
        name="c",
        adapter="anthropic",
        model="claude-sonnet-5-5",
        capabilities={"structured_output": "native_schema"},
    )
    p = AnthropicProvider(prof, client=Client())
    p.ping()
    assert state["timeout"]
    state["fail"] = True
    with pytest.raises(LLMError, match="401 bad key"):
        p.ping()
