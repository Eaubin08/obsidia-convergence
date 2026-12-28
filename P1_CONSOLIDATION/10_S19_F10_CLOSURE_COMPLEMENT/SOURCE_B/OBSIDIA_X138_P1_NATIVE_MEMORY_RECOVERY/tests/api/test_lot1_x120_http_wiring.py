"""
LOT 1 (X138) regression tests: X120 multimodal fusion / PWS admission, the
shared X120 loader, and the HTTP /api/brody/chat wiring.

Invariants: HOLD/DENY/CLARIFY are never turned into SUCCESS/KNOWN; telemetry is
never inferred from text; KX108 stays the decision authority.
"""
import os
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from apps.obsidia_api.main import app
import apps.obsidia_api.routes.brody as brody_route

client = TestClient(app)
ENTRY = "world://pws/sensor_entity"


def _fusion_module():
    try:
        import brody.adapters.x120_multimodal_context as m
    except ImportError as exc:  # WORLD unresolved -> explicit, not a silent PASS
        pytest.skip(f"WORLD_DEPENDENCY_UNRESOLVED: {exc}")
    return m


def _run(m, telemetry):
    reg, trace = m.MultimodalContextFusion().assemble_multimodal_working_state(
        "test", telemetry=telemetry)
    return reg, trace


# ---------------------------------------------------------------- X120 / PWS
def test_observed_valid_is_known():
    m = _fusion_module()
    reg, trace = _run(m, {"quality": 0.9, "coordinate": 3.0, "source": "OBSERVED"})
    assert reg.get(ENTRY).status == m.StateStatus.KNOWN
    assert trace["rejections"] == []


@pytest.mark.parametrize("mode", ["HOLD_SOURCE", "HOLD_TIME", "HOLD_FRAME", "HOLD_QUALITY"])
def test_pws_hold_modes_are_unknown_with_rejection(monkeypatch, mode):
    m = _fusion_module()
    monkeypatch.setattr(m.pws, "update",
                        lambda s, r: {**s, "mode": mode, "contradictions": ["X"]})
    reg, trace = _run(m, {"quality": 0.9, "coordinate": 3.0})
    assert reg.get(ENTRY).status == m.StateStatus.UNKNOWN
    assert reg.get(ENTRY).payload["mode"] == mode
    assert any(r.get("reason") == mode for r in trace["rejections"])


def test_real_pws_non_sensor_source_is_hold_source_unknown():
    m = _fusion_module()
    reg, trace = _run(m, {"quality": 0.9, "coordinate": 3.0, "source": "ORACLE"})
    assert reg.get(ENTRY).status == m.StateStatus.UNKNOWN
    assert any(r.get("reason") == "HOLD_SOURCE" for r in trace["rejections"])


def test_low_quality_is_unknown():
    m = _fusion_module()
    reg, trace = _run(m, {"quality": 0.2, "coordinate": 3.0})
    assert reg.get(ENTRY).status == m.StateStatus.UNKNOWN
    assert trace["rejections"]


@pytest.mark.parametrize("bad", [
    {"coordinate": 1.0},                          # quality missing
    {"quality": float("nan"), "coordinate": 1.0},
    {"quality": 1.5, "coordinate": 1.0},
    {"quality": 0.9, "coordinate": float("inf")},
    {"quality": "high", "coordinate": 1.0},
    {"quality": 0.9, "coordinate": 1.0, "source": 7},
])
def test_invalid_telemetry_is_rejected_not_raised(bad):
    m = _fusion_module()
    reg, trace = _run(m, bad)
    assert reg.get(ENTRY).status == m.StateStatus.UNKNOWN
    assert any(str(r.get("reason", "")).startswith("TELEMETRY_NOT_ADMITTED")
               for r in trace["rejections"])


def test_pws_valueerror_is_rejected(monkeypatch):
    m = _fusion_module()

    def boom(s, r):
        raise ValueError("INVALID_TIME")
    monkeypatch.setattr(m.pws, "update", boom)
    reg, trace = _run(m, {"quality": 0.9, "coordinate": 1.0})
    assert reg.get(ENTRY).status == m.StateStatus.UNKNOWN
    assert any("INVALID_TIME" in str(r.get("reason")) for r in trace["rejections"])


def test_spatial_valid_and_grammatical_contradiction():
    m = _fusion_module()
    _, trace = m.MultimodalContextFusion().assemble_multimodal_working_state(
        "t", spatial_edges=[("box_A", "box_B", "IN_FRONT_OF"), ("NP_DOG", "NP_CAT", "SUBJECT")])
    assert "IMAGE_SPATIAL_TOPOLOGY" in trace["modalities_ingested"]
    assert len(trace["rejections"]) == 1  # grammatical relation kept out of the scene graph


def test_context_copy_is_same_contract():
    _fusion_module()
    import brody.context.x120_multimodal_context as c
    assert hasattr(c, "MultimodalContextFusion")


# ------------------------------------------------------------------- loader
def test_loader_registers_and_caches(monkeypatch):
    from brody.orchestration import session_orchestrator as so
    monkeypatch.delenv("UCR06_SUPPORT_DIR", raising=False)
    d = so._resolve_x120_support_dir()
    assert d and d.endswith("adapters")
    m1 = so._load_x120_module(d, "x120_procedural_adapter.py")
    m2 = so._load_x120_module(d, "x120_procedural_adapter.py")
    assert m1 is m2
    assert sys.modules["_obsidia_x120_x120_procedural_adapter"] is m1


def test_loader_missing_file_raises():
    from brody.orchestration import session_orchestrator as so
    with pytest.raises(FileNotFoundError):
        so._load_x120_module(os.path.dirname(__file__), "no_such_adapter.py")


def test_support_dir_env_invalid_falls_back(monkeypatch, tmp_path):
    from brody.orchestration import session_orchestrator as so
    monkeypatch.setenv("UCR06_SUPPORT_DIR", str(tmp_path))
    assert so._resolve_x120_support_dir().endswith("adapters")


# --------------------------------------------------------------------- HTTP
class _FakePipeline:
    def __init__(self, verdict="ALLOW", status="SUCCESS"):
        self.calls, self.verdict, self.status = [], verdict, status

    def process_turn(self, query, **kw):
        self.calls.append((query, kw))
        return SimpleNamespace(
            status=self.status, answer_text="ok", structured_payload={},
            route_decision=SimpleNamespace(gate_verdict=self.verdict))


@pytest.fixture
def fake(monkeypatch):
    f = _FakePipeline()
    monkeypatch.setattr(brody_route, "_UCR25_PIPELINE", f)
    brody_route._UCR25_SESSIONS.clear()
    return f


def test_http_forwards_session_language_and_links(fake):
    link = {"telemetry": {"quality": 0.9, "coordinate": 2.0}}
    r = client.post("/api/brody/chat", json={
        "message": "x", "language": "en", "session_id": "s1", "cognitive_graph_links": [link]})
    assert r.status_code == 200
    q, kw = fake.calls[0]
    assert kw["language"] == "en" and kw["session"].session_id == "s1"
    assert kw["cognitive_graph_links"][0]["telemetry"]["quality"] == 0.9
    assert r.json()["decision_authority"] == "KX108_ONLY"


def test_http_session_reuse_and_stateless(fake):
    client.post("/api/brody/chat", json={"message": "a", "session_id": "s2"})
    client.post("/api/brody/chat", json={"message": "b", "session_id": "s2"})
    client.post("/api/brody/chat", json={"message": "c"})
    assert fake.calls[0][1]["session"] is fake.calls[1][1]["session"]
    assert fake.calls[2][1]["session"] is None


@pytest.mark.parametrize("payload", [
    {"cognitive_graph_links": [{"telemetry": {"quality": 2.0, "coordinate": 1.0}}]},
    {"cognitive_graph_links": [{"unknown_field": 1}]},
    {"cognitive_graph_links": [{}]},
    {"cognitive_graph_links": [{"telemetry": {"quality": 0.5, "coordinate": 1.0, "x": 1}}]},
])
def test_http_invalid_typed_data_is_422(fake, payload):
    r = client.post("/api/brody/chat", json={"message": "x", **payload})
    assert r.status_code == 422
    assert fake.calls == []


@pytest.mark.parametrize("verdict", ["HOLD", "DENY", "CLARIFY"])
def test_http_guards_are_propagated_never_success(monkeypatch, verdict):
    f = _FakePipeline(verdict=verdict, status="REFUSAL_JUSTIFIED")
    monkeypatch.setattr(brody_route, "_UCR25_PIPELINE", f)
    d = client.post("/api/brody/chat", json={"message": "x"}).json()
    assert d["gate_verdict"] == verdict and d["hold_or_refusal"] is True
    if verdict in ("DENY", "HOLD"):
        assert d["status"] != "SUCCESS"  # UCR25 gate can never be shown as SUCCESS


def test_http_legacy_only_fields_bypass_hook(fake):
    client.post("/api/brody/chat", json={"message": "x", "external_data_source_id": "abc"})
    assert fake.calls == []


def test_http_legacy_contract_fields_kept(fake):
    d = client.post("/api/brody/chat", json={"message": "x", "language": "fr"}).json()
    for k in ("readonly", "advisory_only", "emits_act", "emits_verdict", "memory_write",
              "kernel_mutation", "real_action", "translation_trace"):
        assert k in d
    assert d["translation_trace"]["allowed_to_decide"] is False
    assert d["translation_trace"]["readonly"] is True


def test_http_merges_ucr25_into_legacy_contract(fake):
    d = client.post("/api/brody/chat", json={"message": "x"}).json()
    assert "context_packet" in d and "translation_trace" in d  # legacy keys intact
    assert d["ucr25_runtime"]["ucr25_runtime_status"] == "EXECUTED"
    assert len(fake.calls) == 1  # hook really executed


def test_http_ucr25_failure_is_explicit_and_legacy_survives(monkeypatch):
    class Boom:
        def process_turn(self, *a, **k):
            raise RuntimeError("down")
    monkeypatch.setattr(brody_route, "_UCR25_PIPELINE", Boom())
    r = client.post("/api/brody/chat", json={"message": "x"})
    assert r.status_code == 200
    assert r.json()["ucr25_runtime"]["ucr25_runtime_status"] == "ERROR:RuntimeError"
    assert "response" in r.json()


def test_x120_has_single_pws_admission_block():
    import pathlib
    for rel in ("brody/adapters/x120_multimodal_context.py", "brody/context/x120_multimodal_context.py"):
        src = (pathlib.Path(__file__).resolve().parents[2] / rel).read_text(encoding="utf-8")
        assert src.count("pws.update(") == 1
        assert "REPO_ROOTS" not in src


# ------------------------------------------- real process_turn (no fake)
@pytest.fixture(scope="module")
def real_pipeline():
    _fusion_module()
    from brody.orchestration import BrodyConversationalPipeline, GovernedQwenFallback
    return BrodyConversationalPipeline(
        qwen_fallback=GovernedQwenFallback(enabled=False, endpoint="http://127.0.0.1:1/v1"))


_Q = "Quelle est la position de l'obstacle ?"


def _fusion_trace(turn):
    assert "ucr06.multimodal_fusion" in (turn.native_modules_invoked or [])
    return (turn.structured_payload or {})["ucr06_multimodal_fusion"]


def test_real_turn_observed_valid_success(real_pipeline):
    t = real_pipeline.process_turn(_Q, language="fr", cognitive_graph_links=[
        {"telemetry": {"quality": 0.95, "coordinate": 4.0, "source": "OBSERVED"}}])
    assert t.status == "SUCCESS" and _fusion_trace(t)["rejections"] == []


def test_real_turn_hold_source_is_never_success(real_pipeline):
    t = real_pipeline.process_turn(_Q, language="fr", cognitive_graph_links=[
        {"telemetry": {"quality": 0.95, "coordinate": 4.0, "source": "ORACLE"}}])
    assert t.status != "SUCCESS"
    assert [r["reason"] for r in _fusion_trace(t)["rejections"]] == ["HOLD_SOURCE"]


def test_real_turn_spatial_valid_and_contradictory(real_pipeline):
    ok = real_pipeline.process_turn(_Q, language="fr", cognitive_graph_links=[
        {"spatial_edges": [("box_A", "box_B", "IN_FRONT_OF")]}])
    bad = real_pipeline.process_turn(_Q, language="fr", cognitive_graph_links=[
        {"spatial_edges": [("box_A", "box_B", "IN_FRONT_OF"), ("NP_DOG", "NP_CAT", "SUBJECT")]}])
    assert ok.status == "SUCCESS" and not _fusion_trace(ok)["rejections"]
    assert bad.status != "SUCCESS" and _fusion_trace(bad)["rejections"]


def test_real_turn_without_typed_links_does_not_invent_telemetry(real_pipeline):
    t = real_pipeline.process_turn("distance 4.0 qualité 0.95 obstacle", language="fr")
    assert "ucr06.multimodal_fusion" not in (t.native_modules_invoked or [])


def test_real_turn_session_keeps_turns(real_pipeline):
    from brody.orchestration.session_orchestrator import BrodyDialogueSession
    s = BrodyDialogueSession(session_id="lot1_sess")
    real_pipeline.process_turn(_Q, session=s, language="fr")
    real_pipeline.process_turn(_Q, session=s, language="fr")
    assert len(s.turns) == 2


def test_world_modules_load_from_native_sources():
    m = _fusion_module()
    for mod in (m.pws, m.csg, m.c0):
        assert "brody-world-physique-image" in mod.__file__


def test_http_unknown_language_normalised(fake):
    d = client.post("/api/brody/chat", json={"message": "x", "language": "zz"}).json()
    assert fake.calls[0][1]["language"] == "fr" and d["language_effective"] == "fr"
