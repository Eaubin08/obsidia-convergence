"""P1-FUNCTIONAL-03 : arrêt réel d'un processus, pilote en lecture, gouvernance propagée, preuves de campagne relues."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests" / "integration")):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_functional03_campaign_v1 as K  # noqa: E402
import obsidia_p1_functional03_data_v1 as F  # noqa: E402
import obsidia_p1_functional03_runs_v1 as R  # noqa: E402
import obsidia_p1_integrated_journeys_v1 as J  # noqa: E402
import obsidia_p1_internal_pilot_v1 as IP  # noqa: E402
import obsidia_p1_scheduler_v1 as O  # noqa: E402
import obsidia_p1_workflow_functions_v1 as WF  # noqa: E402

M = "mission:lot-0"


def test_processus_tue_pendant_une_construction_puis_repris(tmp_path):
    """Un vrai travailleur, tué au milieu d'une étape ; un autre processus reprend depuis la base."""
    s = S.Service(tmp_path / "s")
    org = K.ouvrir(s, "ATELIER", K.famille("gestion")[0][1])["organisation"]
    ps = O.demarrer(tmp_path / "s", nombre=1, duree_max_s=300, bail_s=5.0)
    try:
        R._attendre(s, [org], lambda x: any(v["situation"] == "EN_COURS" and "construire" in v["motif"]["etapes"] for v in x.values()), 200)
    finally:
        R._arreter(ps)
    avant = K.lire(s, org)["resultats"]
    assert {"choisir", "contrat"} <= set(avant) and "construire" not in avant
    ps = O.demarrer(tmp_path / "s", nombre=1, duree_max_s=300, bail_s=5.0)
    try:
        R._attendre(s, [org], lambda x: all(v["situation"] == "ATTENTE_APPROBATION" for v in x.values()), 200)
    finally:
        R._arreter(ps)
    apres = K.lire(s, org)["resultats"]
    assert all(apres[i] == r for i, r in avant.items()) and apres["essayer"]["etat"] == "FAITE"
    assert R._situations(s, [org])[(org, M)]["interruptions"] == 1
    assert R._op(s, org, "preuves.verifier")["journal"] > 0


def test_decision_fictive_limitee_aux_laboratoires(tmp_path):
    s = S.Service(tmp_path)
    for o in ("org:obsidia", "org:inconnue"):
        with pytest.raises(PermissionError):
            J.decider(s, o, laboratoires=(*K.LABOS, "org:obsidia"))


def releve():
    d = [{"garde": g, "etat": "RESTANT", "fichier": f"assembly/x/{i}.py"} for i, g in enumerate(["a", "a", "b"])]
    return {"acquis": {"disputes": [*d, {"garde": "a", "etat": "TRANCHE_EN_AVAL", "fichier": "y.py"}], "suspendus": {}, "documents": []}, "chantiers": []}


def test_pilote_trois_familles_de_propositions(monkeypatch):
    monkeypatch.setattr(IP, "comprendre", lambda o: {})
    monkeypatch.setattr(IP, "diagnostiquer", lambda o, c: {"diagnostics": []})
    c = K.pilote_contrats(releve())
    assert [(x["point"], x["fichiers"]) for x in c["gouvernance"]["tables"]["points"]] == [("dispute-a", 2), ("dispute-b", 1)]          # ce qui est tranché n'est pas redemandé
    assert all("attendre" in l["valeurs"] for l in c["gouvernance"]["leviers"])                                                          # attendre reste un choix
    assert set(c) >= {"gouvernance", "optimisation", "construction"} and c["gouvernance"]["hypotheses"]


def test_incident_contradictoire_sans_coupable():
    import obsidia_p1_service_lab_v1 as L
    o = L.organisation("org:f3-incident", equipe=("actor:ada", "actor:lin", "actor:noe"))
    e = next(t for t in K.incident("org:f3-incident", "http://127.0.0.1:1")["contrat"]["etapes"] if t["id"] == "incident")["entree"]
    fait = {"etat": "FAITE", "sortie_sha256": "ab" * 32}
    ctx = lambda am: {"org": o, "at": "2026-12-29T10:00:00Z", "mission_ref": M, "acteur": "actor:lin", "delegation": None, "porte": lambda: {"status": "HOLD"}, "amont": am, "graphe": {}}  # noqa: E731
    r = WF.executer("incident.examiner", e, ctx({"avant": fait, "apres": fait}))
    assert r["conforme"], r["raisons"]
    assert r["sortie"]["faute_attribuee"] is False and r["sortie"]["cause"] == "INCONNUE" and len(r["sortie"]["versions_entendues"]) == 2
    assert "PREUVE_SANS_RESULTAT_AMONT" in " ".join(WF.executer("incident.examiner", e, ctx({"avant": fait}))["raisons"])


# ═════════ preuves de campagne : relues, pas déclarées ═════════
def _dossier():
    import obsidia_p1_functional03_state_v1 as E
    return E


def test_les_livrables_se_recalculent_depuis_les_preuves():
    E = _dossier()
    for n, x in E.construire().items():
        assert json.loads((E.DOSSIER / n).read_text(encoding="utf-8")) == json.loads(json.dumps(x)), n


def test_la_campagne_tient_ses_promesses():
    c = json.loads((_dossier().DOSSIER / "PREUVES" / "LONGITUDINAL.json").read_text(encoding="utf-8"))
    p = c["periodes"]
    assert p[0]["processus_tues"] == 2 and p[0]["etapes_coupees"] and p[0]["resultats_refaits_a_tort"] == []
    assert {m["etat"] for m in c["missions"].values()} <= {"TERMINEE", "CLOTUREE"} and c["pilote"]["decision_prise"] is False
    assert p[2]["decision_tardive"] and p[2]["resultats_conserves_apres_attente"] == p[2]["resultats_avant_attente"]
    assert p[2]["contrainte_contradictoire"]["proposition"] == "IGNOREE" and p[3]["gardes"] == p[3]["faites_avant"]
    a = json.loads((_dossier().DOSSIER / "PREUVES" / "ATELIER.json").read_text(encoding="utf-8"))
    assert len(a["missions"]) == 14 + sum(map(len, F.FAMILLES.values())) + 4 and all(m["etat"] == "TERMINEE" and m["contrat"]["reussite"] for m in a["missions"].values())
