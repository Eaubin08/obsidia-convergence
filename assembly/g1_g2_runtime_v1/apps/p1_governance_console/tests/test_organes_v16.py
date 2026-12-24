"""BUILD 06 : organes natifs en lecture seule et isolation d'Obsidure entre espaces de travail."""
from __future__ import annotations

import os

import pytest

from test_atelier_v16 import _client

F = {"environment": "FOUNDER"}
DEMANDE = "Crée une classe {} avec nom dans src/client.py"


def test_obsidure_est_isole_par_espace(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_WORKSPACE", str(tmp_path / "ObsidiaWorkspace" / "default"))
    c = _client(tmp_path)
    dire = lambda e, n: c.post("/api/v16/atelier/say", params=F, json={"message": DEMANDE.format(n), "scope": f"obsidure-{e}"}).json()["reply"]
    lire = lambda e: c.get("/api/v16/atelier/conversation", params={**F, "scope": f"obsidure-{e}"}).json()["messages"]
    etat = lambda e: c.get("/api/v16/workspace", params={**F, "espace": e}).json()
    assert etat("aaaa1")["created"] is False and not (tmp_path / "ObsidiaWorkspace" / "espace-aaaa1").exists()  # regarder ne crée rien
    a, b = dire("aaaa1", "Alpha"), dire("bbbb2", "Beta")
    assert a["status"] == b["status"] == "OBSIDURE_PLAN" and a["plan"]["root"] != b["plan"]["root"]
    assert "Alpha" in str(lire("aaaa1")) and "Beta" not in str(lire("aaaa1")) and "Alpha" not in str(lire("bbbb2"))
    assert c.get("/api/v16/atelier/conversation", params={**F, "scope": "obsidure"}).json()["messages"] == []
    tok = {"confirm_token": a["plan"]["confirm_token"]}
    for ailleurs in ("bbbb2", ""):
        r = c.post("/api/v16/workspace/apply", params={**F, "espace": ailleurs}, json=tok)
        assert r.status_code == 409 and r.json()["detail"]["reason"] == "PLAN_D_UN_AUTRE_ESPACE"
    assert c.post("/api/v16/workspace/apply", params={**F, "espace": "aaaa1"}, json=tok).json()["checks"]["compiles"] is True
    c.post("/api/v16/workspace/apply", params={**F, "espace": "bbbb2"}, json={"confirm_token": b["plan"]["confirm_token"]})
    c.post("/api/v16/workspace/keep", params={**F, "espace": "aaaa1"}, json={"message": "Alpha"})
    assert c.post("/api/v16/workspace/undo", params={**F, "espace": "bbbb2"}).json()["ok"] is True
    assert etat("aaaa1")["files"].count("src/client.py") == 1 and "src/client.py" not in etat("bbbb2")["files"] and "src/client.py" not in etat("")["files"]


@pytest.mark.parametrize("mauvais", ["../x", "A B", "a", "x" * 40])
def test_identifiant_d_espace_refuse(tmp_path, mauvais):
    assert _client(tmp_path).get("/api/v16/workspace", params={**F, "espace": mauvais}).status_code == 422


def _module(c):
    return c.get("/api/v16/organes/translator", params=F).json()


def test_programme_absent_dit_comme_tel(tmp_path):
    """Hors du socle P1, le module n'existe pas : l'absence est nommée, sans résultat."""
    r = _module(_client(tmp_path))
    assert r["ok"] or (r["reason"] == "RUNTIME_ABSENT" and "edges" not in r and "result" not in r)


@pytest.mark.skipif(not os.environ.get("OBSIDIA_P1_ASSEMBLY"), reason="module présent dans le socle P1 seulement : définir OBSIDIA_P1_ASSEMBLY")
def test_translator_vrai_appel_pertes_et_refus(tmp_path):
    c = _client(tmp_path)
    appel = lambda o, **b: c.post(f"/api/v16/organes/{o}", params=F, json=b).json()
    cat = c.get("/api/v16/organes/translator", params=F).json()
    assert cat["ok"] and len(cat["edges"]) > 10
    r = appel("translator", source_format="JSON_TEXT", target_format="JSON_VALUE", source='{"b": 1}')
    assert r["ok"] and r["result"] == {"b": 1} and r["information_loss"] and r["verification"]["semantic_equivalence_verified"] is False
    assert "NOT_GENERALLY_INVERTIBLE" in appel("translator", source_format="PYTHON_SOURCE", target_format="PYTHON_BYTECODE", source="x = 1\n")["inverses"]
    for bad in (dict(source_format="JSON_TEXT", target_format="JSON_VALUE", source="{mal"), dict(source_format="JSON_TEXT", target_format="INCONNU", source="{}"),
                dict(source_format="DOCX_BYTES", target_format="IR_VALUE", source="x"), dict(source_format="JSON_TEXT", target_format="JSON_VALUE", source=" ")):
        r = appel("translator", **bad)
        assert r["ok"] is False and r["reason"] and "result" not in r
    r = appel("reverse", source_format="JSON_TEXT", target_format="JSON_VALUE", source='{"b":1,  "a":2}')["restoration"]
    assert r["restored_equals_source"] is True and r["intrinsic_inverse_claimed"] is False


def test_jarvis_memoire_obsidure_reels_et_reserves(tmp_path):
    c = _client(tmp_path)
    j = c.post("/api/v16/organes/jarvis", params=F, json={"message": "Que sais-tu de KX108 ?"}).json()
    assert j["ok"] and j["route"] and j["executed"] is False and j["authority"] == "NONE"
    m = c.get("/api/v16/organes/memoire", params=F).json()
    assert m["index_found"] and m["record_count"] > 0 and m["records_with_authority"] == 0
    assert c.get("/api/v16/organes/obsidure", params=F).json()["ok"]
    for f in (lambda e: c.get("/api/v16/organes/memoire", params={"environment": e}), lambda e: c.post("/api/v16/organes/jarvis", params={"environment": e}, json={"message": "x"})):
        assert f("CLIENT").status_code == 403
    assert c.get("/api/v16/organes/inconnu", params=F).status_code == 404


def test_absence_de_runtime_dite_sans_resultat(tmp_path, monkeypatch):
    monkeypatch.setenv("OBSIDIA_UNIFIED_PATH", str(tmp_path / "vide"))
    c = _client(tmp_path)
    assert c.post("/api/v16/organes/jarvis", params=F, json={"message": "x"}).json()["reason"] == "RUNTIME_ABSENT"
    assert c.get("/api/v16/organes/memoire", params=F).json() == {"read_only": True, "authority": "NONE", "kernel_authority": "KX108_ONLY", "execution_authorized": False, "ok": False, "reason": "RUNTIME_ABSENT"}
