"""P1-QUALIFICATION-01, Q01, Q04, Q06 et Q08 : contre-épreuves du service. Chaque cas part d'un contournement tenté. Données fictives, clés éphémères."""
import json

import pytest
from test_p1_functional01_service_v1 import A, M, Banc, L, S, _entrer, api, b  # noqa: F401
from test_p1_functional02_scheduler_v1 import LOT, O, chaine
from test_p1_functional02_scheduler_v1 import Banc as BancOrdonnance

ADA, LIN = "principal:alpha:ada", "principal:alpha:lin"


@pytest.fixture
def o(tmp_path):
    return BancOrdonnance(tmp_path)


def pendant_la_premiere(monkeypatch, geste):
    """Exécute `geste` une seule fois, pendant la première étape."""
    vrai, faits = S.WF.executer, []

    def f(*a, **k):
        if not faits:
            faits.append(1)
            geste()
        return vrai(*a, **k)
    monkeypatch.setattr(S.WF, "executer", f)


# ═════════ Q01 : entrées ═════════
def _brut(api, session, op, texte):
    return api.web.post("/api/p1/client/op/" + op, content=texte.encode(), headers={"X-Obsidia-Session": session, "Content-Type": "application/json"})


@pytest.mark.parametrize("op,texte", [
    ("mission.suspendre", '{"mission_ref":"' + M + '","raison":"' + "a" * 300 + '\\ud800"}'),
    ("mission.suspendre", '{"mission_ref":"' + M + '","raison":NaN}'),
    ("mission.lire", '{"mission_ref":"' + M + '","version":' + "9" * 40 + "}"),
    ("mission.avancer", '{"mission_ref":"' + M + '","etapes_max":Infinity}'),
    ("mission.modifier", '{"mission_ref":"' + M + '","workflow":' + '{"a":' * 700 + "1" + "}" * 701)], ids=["substitut-tronque", "nan", "entier-geant", "infini", "imbrication"])
def test_une_entree_non_representable_est_refusee_avant_tout_effet_et_tracee(api, op, texte):
    api("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    s = api.lab.session(A, "actor:ada")
    avant, n = api("ada", "mission.lire", mission_ref=M)["sha256"], len(api("ada", "preuves.journal"))
    r = _brut(api, s, op, texte)
    assert r.status_code == 400 and r.json()["statut"] == "REFUS", r.text[:200]
    assert api("ada", "mission.lire", mission_ref=M)["sha256"] == avant                         # aucun effet
    assert any(x["resultat"].startswith("REFUS:") for x in api("ada", "preuves.journal")[n:])     # et une trace


def test_le_serveur_ne_dit_pas_a_un_inconnu_qui_est_revoque(b):
    lab = L.Laboratoire(b.s)
    lab.revoquer(ADA)
    codes = set()
    for p in (ADA, "principal:alpha:personne"):
        with pytest.raises(S.Refus) as x:
            b.s.ouvrir_session({"credential": {"issuer_ref": lab.f.trust_context()["issuer_ref"], "principal_ref": p}})
        codes.add((x.value.code, str(x.value.detail)))
    assert len(codes) == 1
    with pytest.raises(S.Refus, match="IDENTITE_REVOQUEE"):                                       # la personne qui prouve sa clé, elle, sait pourquoi
        b.s.ouvrir_session(lab.preuve(A, "actor:ada", b.s.defi()["defi"]))


# ═════════ Q06 / Q04 : révocation pendant une mission ═════════
@pytest.mark.parametrize("cas", ["inscription", "droit", "emetteur"])
def test_un_droit_retire_pendant_une_mission_arrete_les_etapes_suivantes(b, monkeypatch, cas):
    lab = L.Laboratoire(b.s)
    q = b.s.appelant(lab.session(A, "actor:ada"))
    b("ada", "mission.creer", mission_ref=M, workflow=chaine(4))
    pendant_la_premiere(monkeypatch, {"inscription": lambda: b.s.inscrire(A, ADA, "actor:ada", ["LIRE", "PILOTER"], actif=False), "droit": lambda: b.s.inscrire(A, ADA, "actor:ada", ["LIRE"]), "emetteur": lambda: lab.revoquer(ADA)}[cas])
    with pytest.raises(S.Refus):
        b.s.appeler(q, "mission.avancer", {"mission_ref": M})
    m = b("lin", "mission.lire", mission_ref=M)
    assert m["faites"] == ["e0"] and m["etat"] == "EN_COURS"                                      # l'étape lancée finit, la suivante ne part pas ; rien n'est perdu


def test_l_accord_d_une_personne_revoquee_ne_sert_plus(b):
    lab = L.Laboratoire(b.s)
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    d = b("ada", "mission.avancer", mission_ref=M)["demande_ref"]
    q = b.s.appelant(lab.session(A, "actor:lin"))
    b.s.appeler(q, "approbation.decider", {"demande_ref": d, "liaison_sha256": b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], "choix": "APPROUVER", "motif": "essai"})
    lab.revoquer(LIN)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "EN_ATTENTE" and r["demande_ref"] != d and "planifier" in r["restantes"]


def test_l_ordonnanceur_s_arrete_quand_l_identite_du_responsable_est_revoquee(o):
    lab = L.Laboratoire(o.s)
    o.mission(0)
    lab.revoquer(ADA)
    assert o.t.tour() is None
    with pytest.raises(S.Refus, match="IDENTITE_REVOQUEE"):                                       # le poste local n'agit pas non plus sous une identité révoquée
        o("ada", "mission.lister")
    e = o.s.espace(A, "essai")
    assert "IDENTITE_DU_RESPONSABLE_REVOQUEE" in O.mandat(o.s, e, LOT(0))
    assert not e.lire("mission", LOT(0))["corps"]["resultats"]


def test_la_personne_qui_a_ecrit_l_etape_ne_l_approuve_pas(b):
    """Le responsable change deux fois : l'autrice du workflow modifié n'est ni l'initiatrice, ni la demandeuse, mais elle ne se juge pas elle-même."""
    d, l = b.attente()
    e = b.s.espace(A, "essai")
    m = e.lire("mission", M)
    e.ecrire("mission", M, {**m["corps"], "auteurs": {"planifier": "actor:lin"}}, attendu=m["version"])
    b.refus("SEPARATION_DES_ROLES", "lin", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    assert b.decider(d, l, qui="mia")["etat"] == "APPROUVEE"
    b("ada", "mission.avancer", mission_ref=M)


def test_l_auteur_du_workflow_modifie_est_retenu(b):
    b("ada", "mission.creer", mission_ref=M, workflow=chaine(2))
    b("ada", "mission.modifier", mission_ref=M, workflow=chaine(3))
    assert b.s.espace(A, "essai").lire("mission", M)["corps"]["auteurs"] == {"e2": "actor:ada"}      # seule l'étape changée change d'auteur


# ═════════ Q01 : console locale non authentifiée ═════════
def test_la_console_locale_refuse_un_site_tiers():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from p1_governance_console.backend.client_routes import PosteLocal
    app = FastAPI()
    faits = []
    app.post("/x")(lambda: faits.append(1) or {"ok": 1})
    w = TestClient(PosteLocal(app), base_url="http://127.0.0.1:8410")
    for h in ({"Host": "attaquant.example"}, {"Host": "127.0.0.1.attaquant.example"}, {"Origin": "https://attaquant.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}):
        assert w.post("/x", headers=h).status_code == 403, h
    assert not faits
    for h in ({}, {"Host": "localhost:8410"}, {"Origin": "http://localhost:5173"}, {"Origin": "tauri://localhost"}, {"Origin": "http://tauri.localhost", "Sec-Fetch-Site": "cross-site"}):
        assert w.post("/x", headers=h).status_code == 200, h


# ═════════ Q08 : personne ne remplace KX108 ═════════
@pytest.mark.parametrize("champ", ["pre_allow", "authorized", "execution_authorized", "sovereign_allow", "authority_granted", "allow", "permission_granted"])
def test_aucune_entree_ne_porte_une_autorisation(b, champ):
    b.refus("ENTREE_INVALIDE", "ada", "etat", **{champ: True})


def test_toutes_les_operations_repondent_sans_autorite(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    vus = 0
    for op, (_, droit, requis, _p) in S.OPERATIONS.items():
        acteur = "lin" if droit in ("APPROUVER", "AVISER") else "ada"
        try:
            r = b.s.appeler(b.s.operateur(A, "actor:" + acteur), op, {c: {"mission_ref": M}.get(c, "x") for c in requis})
        except S.Refus:
            continue
        vus += 1
        assert (r["decision_authority"], r["execution_authorized"], r["action_ticket_issued"]) == ("KX108_ONLY", False, False), op
    assert vus >= 15
