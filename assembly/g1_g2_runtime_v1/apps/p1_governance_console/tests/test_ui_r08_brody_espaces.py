"""UI-R08 : chaque espace de travail garde sa propre conversation avec Brody. Base jetable, clé synthétique."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from p1_governance_console.backend.api import create_app  # noqa: E402
from p1_governance_console.backend.workstation.access import FounderAccess  # noqa: E402

KEY = "cle-synthetique-de-test-" * 3
F = {"X-Obsidia-Environment": "FOUNDER", "X-Obsidia-Founder-Key": KEY}
SAY, CONV = "/api/v16/atelier/say", "/api/v16/atelier/conversation"


@pytest.fixture()
def web(tmp_path):
    return TestClient(create_app(tmp_path / "t.db", founder_access=FounderAccess(KEY)), base_url="http://127.0.0.1:8420")


def lire(web, scope):
    return web.get(CONV, params={"environment": "FOUNDER", "scope": scope}, headers=F).json()["messages"]


def test_une_conversation_par_espace(web):
    r = web.post(SAY, params={"environment": "FOUNDER"}, headers=F, json={"message": "Qui est Brody ?", "scope": "brody-abc123"})
    assert r.status_code == 200, r.text
    assert any("Qui est Brody" in str(m) for m in lire(web, "brody-abc123"))
    assert lire(web, "brody-def456") == [] and lire(web, "brody") == []


def test_effacer_un_espace_ne_touche_pas_les_autres(web):
    for s in ("brody", "brody-abc123"):
        web.post(SAY, params={"environment": "FOUNDER"}, headers=F, json={"message": "Bonjour", "scope": s})
    web.request("DELETE", CONV, params={"environment": "FOUNDER", "scope": "brody-abc123"}, headers=F)
    assert lire(web, "brody-abc123") == [] and lire(web, "brody")


def test_client_refuse(web):
    c = {"X-Obsidia-Environment": "CLIENT"}
    assert web.post(SAY, params={"environment": "CLIENT"}, headers=c, json={"message": "x", "scope": "brody-abc123"}).status_code == 403
    assert web.get(CONV, params={"environment": "CLIENT", "scope": "brody-abc123"}, headers=c).status_code == 403


def test_portee_mal_formee_rejoint_la_conversation_commune(web):
    """Comportement d'avant R08 : une portée inconnue vaut « all ». Elle n'ouvre jamais une clé libre dans la base."""
    web.post(SAY, params={"environment": "FOUNDER"}, headers=F, json={"message": "Bonjour", "scope": "brody"})
    for s in ("brody-ABC", "brody-../x", "brody-a", "brody-" + "a" * 40):
        assert lire(web, s) == lire(web, "all") == [], s
    assert lire(web, "brody")
