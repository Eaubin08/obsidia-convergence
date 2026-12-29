"""P1-METADATA-02 : composition des trois Codex, chaînes, consommateur récupéré, rejeu des registres. Aucune autorité fabriquée."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
for p in (str(RUNTIME), str(RUNTIME / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import obsidia_p1_functions_cli_v1 as F  # noqa: E402
import obsidia_p1_ir_graph_consumer_v1 as K  # noqa: E402
import obsidia_p1_registry_replay_v1 as R  # noqa: E402
import obsidia_p1_reunification_state_v1 as S  # noqa: E402
import obsidia_p1_reunification_v1 as U  # noqa: E402

HOLD = {"status": "HOLD", "reason": "FIXTURE", "execution_authorized": False, "action_ticket_issued": False}
MANDAT = {"mandate_id": "m", "allowed_operations": ["CONSTRUCT"], "allowed_formats": ["PYTHON_SOURCE"], "rights": ["READ", "BUILD_CANDIDATE"], "expires_at": "2099-01-01T00:00:00+00:00"}
AT = "2026-12-15T10:00:00Z"
AVANT = "def f(x):\n    y = x + 1\n    z = y * 2\n    return z\n\ndef g(v):\n    return len(v)\n"


def _run(base, *argv):
    return F.main(["--base", str(base), *argv])


def _besoin(**k):
    return {"nom": "total", "titre": "Calcul", "objectif": "Construire un total", "formats": ["PYTHON_SOURCE"], "cible": "periphery/agents/p1_lab_total.py", "fonctions": ["total"],
            "source": "def total(prix, quantite):\n    return prix * quantite + quantite\n", "cas": [{"nom": "simple", "expression": "total(2, 3)", "attendu": 9}], **k}


def _statuts(r):
    return {e["etape"]: e["statut"] for e in r["etapes"]}


# ── consommateur récupéré ──
def test_recovered_consumer_is_byte_identical_and_refuses_a_tampered_graph():
    src = Path(K.__file__).read_text(encoding="utf-8")
    seg = src.split("# --- DEBUT SEGMENT RECUPERE ---\n", 1)[1].split("# --- FIN SEGMENT RECUPERE ---", 1)[0]
    empreintes = {hashlib.sha256(x.encode()).hexdigest() for x in (seg, seg.rstrip("\n") + "\n", seg.strip("\n") + "\n")}
    assert K.SEGMENT_SHA256 in empreintes
    from obsidia_ir_operation_graph_v1 import trace_to_operation_graph
    from obsidia_ir_trace_v1 import encode_trace_events
    t = encode_trace_events([{"primitive": p, "source_ref": f"t:{i}", "payload": {"i": i}, "capture": "T"} for i, p in enumerate(("READ", "COND"))], source_ref="t")
    g = trace_to_operation_graph(t)
    bon = {"structural_projection": g, "verified_ir_sha256": g["source_ir_sha256"]}
    assert K.consume_p1_ir_operation_graph(bon)["status"] == "CONSUMED_READONLY_STRUCTURAL_GRAPH"
    assert K.consume_p1_ir_operation_graph({**bon, "verified_ir_sha256": "0" * 64})["status"] != "CONSUMED_READONLY_STRUCTURAL_GRAPH"
    faux = json.loads(json.dumps(g))
    faux["nodes"][0]["primitive"] = "WRITE"
    assert K.consume_p1_ir_operation_graph({**bon, "structural_projection": faux})["status"] != "CONSUMED_READONLY_STRUCTURAL_GRAPH"


# ── représentation, équivalence, lois ──
def test_two_representations_agree_and_the_binary_laws_of_both_codex_agree():
    r = U.representer({"a": [1, True, None, "é"], "b": {"c": -2}}, source_ref="t")
    assert r["status"] == "REPRESENTATIONS_CONCORDANTES" and r["relations_derivees"]["derivees"] > 0
    c = U.confronter_lois()
    assert c["status"] == "LOIS_CONCORDANTES" and c["ecarts"] == [] and c["couture_impossible"].startswith("COMPOSITION_REFUSED")


@pytest.mark.parametrize("a,b,d,v", [("(x+1)*(x-1)", "x*x-1", "int", "EQUIVALENCE_PROUVEE_DANS_LE_MODELE"), ("x+y", "x^y", "bits:4", "CONTRE_EXEMPLE"), ("x|x", "x", "bits:8", "EQUIVALENCE_PROUVEE_DANS_LE_MODELE")])
def test_equivalence_is_proved_or_refuted(a, b, d, v):
    assert U.equivalence_textuelle(a, b, d)["verdict"] == v


@pytest.mark.parametrize("a,b,d", [("x/2", "x", "int"), ("x", "x", "reel"), ("x", "x", "bits:0"), ("f(x)", "x", "int"), ("(", "x", "int")])
def test_equivalence_refuses_what_it_does_not_model(a, b, d):
    with pytest.raises(U.ReunificationError):
        U.equivalence_textuelle(a, b, d)


# ── OPTIMISER ──
def test_optimise_preserves_measures_and_ends_on_hold():
    r = U.chaine_optimiser(AVANT, "def f(x):\n    return 2 * x + 2\n\ndef g(v):\n    return len(v)\n", ["f", "g"], objectif="reduire", porte=HOLD)
    assert r["conforme"] and r["porte"]["status"] == "HOLD" and _statuts(r)["PRESERVER"] == "TOUT_PRESERVE"


@pytest.mark.parametrize("apres,attendu", [
    ("def f(x):\n    return 2 * x + 3\n\ndef g(v):\n    return len(v)\n", "f"),                     # contre-exemple
    ("def f(x):\n    return 2 * x + 2\n\ndef g(v):\n    return sum(v)\n", "g"),                     # hors modèle, sans cas : fermé par défaut
    ("def f(x):\n    return 2 * x + 2\n", "g"),                                                       # fonction perdue
    ("def f(x, y):\n    return 2 * x + 2\n\ndef g(v):\n    return len(v)\n", "f"),                  # signature
    ("len = sum\ndef f(x):\n    return 2 * x + 2\n\ndef g(v):\n    return len(v)\n", "g")])         # effet de module
def test_optimise_stops_when_a_function_is_not_preserved(apres, attendu):
    r = U.chaine_optimiser(AVANT, apres, ["f", "g"], objectif="reduire", porte=HOLD)
    assert not r["conforme"] and r["status"] == "CHAINE_ARRETEE" and attendu in _statuts(r)["PRESERVER"]


def test_a_chain_never_passes_if_the_gate_is_not_hold():
    for porte in ({**HOLD, "status": "ALLOW"}, {**HOLD, "execution_authorized": True}, {**HOLD, "action_ticket_issued": True}, {"status": "PORTE_ILLISIBLE"}):
        assert not U.chaine_optimiser(AVANT, AVANT, ["f"], objectif="o", porte=porte)["conforme"]


def test_the_real_kernel_gate_answers_hold():
    p = U.porte_noyau()
    assert p["status"] == "HOLD" and p["execution_authorized"] is False and p["action_ticket_issued"] is False and p["target_mutated"] is False


# ── GOUVERNER ──
def test_govern_reads_native_views_detects_change_and_reports_a_real_gap(tmp_path):
    org = json.loads(Path(F.DEFAULT_INPUT).read_text(encoding="utf-8"))
    vues = {}

    def admin(op):
        vues.setdefault(op, F._admin(op, Path(F.DEFAULT_INPUT), AT))
        return vues[op]
    r = U.chaine_gouverner(org, admin=admin, porte=HOLD)
    s = _statuts(r)
    assert r["conforme"] and s["REPRESENTER"] == "REPRESENTATIONS_CONCORDANTES" and s["CONTINUITE"] == "REFERENCE_CREEE"
    droits = next(e for e in r["etapes"] if e["etape"] == "DROITS ET RESPONSABILITES")
    assert not any("UNASSIGNED" in c for c in droits["constats"])                                      # la responsabilité est portée par actor:ada
    assert _statuts(U.chaine_gouverner(org, admin=admin, porte=HOLD, reference=r["empreintes"]))["CONTINUITE"] == "INCHANGE"
    vide = json.loads(json.dumps(org))
    for a in vide["actor_assignment_extension"]["assignments"]:
        a["responsibility_refs"] = []
    m = U.chaine_gouverner(vide, admin=admin, porte=HOLD, reference=r["empreintes"])
    assert any("UNASSIGNED" in c for e in m["etapes"] for c in e.get("constats", [])) and _statuts(m)["CONTINUITE"].startswith("CHANGEMENT_DETECTE")
    vues["missions"] = {**vues["missions"], "authority_granted": True}                                 # une vue qui prétend accorder une autorité est refusée
    assert not U.chaine_gouverner(org, admin=admin, porte=HOLD)["conforme"]


def test_recovered_build04_example_is_accepted_by_the_native_administration(tmp_path):
    b = U.enveloppe_build04(json.loads((U.VALIDATION / "P1_PRODUCT_BUILD04" / "BUILD04_EXAMPLES_INPUT.json").read_text(encoding="utf-8")))
    p = tmp_path / "b.json"
    p.write_text(json.dumps(b), encoding="utf-8")
    assert U.chaine_gouverner(b, admin=lambda op: F._admin(op, p, AT), porte=HOLD)["conforme"]


# ── CONSTRUIRE ──
@pytest.mark.skipif(shutil.which("wsl.exe") is None, reason="confinement WSL absent")
def test_construct_qualifies_a_candidate_and_refuses_a_failing_case(tmp_path):
    r = U.chaine_construire(_besoin(specification={"total": "(prix + 1) * quantite"}), mandat=MANDAT, base=tmp_path, porte=HOLD)
    s = _statuts(r)
    assert r["conforme"] and s["QUALIFIER"] == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW" and s["TRADUIRE LA STRUCTURE"] == "STRUCTURAL_TRANSLATION_CANDIDATE"
    assert not (RUNTIME / "periphery" / "agents" / "p1_lab_total.py").exists()                         # rien n'est appliqué au dépôt
    f = U.chaine_construire(_besoin(nom="rate", cas=[{"nom": "faux", "expression": "total(2, 3)", "attendu": 8}]), mandat=MANDAT, base=tmp_path, porte=HOLD)
    assert not f["conforme"]


def test_a_failing_wsl_launcher_is_retried_once_and_never_becomes_a_success(monkeypatch):
    import obsidia_p1_engineering_projects_v1 as EP
    appels = []

    class Sortie:
        def __init__(self, code, out=b""):
            self.returncode, self.stdout, self.stderr = code, out, b""

    def lancer(suite):
        def f(*a, **k):
            appels.append(1)
            return suite.pop(0)
        return f
    monkeypatch.setattr(shutil, "which", lambda n: "wsl.exe")
    cas = [{"nom": "a", "expression": "f(1)", "attendu": 1}]
    monkeypatch.setattr(subprocess, "run", lancer([Sortie(0xFFFFFFFF), Sortie(0xFFFFFFFF), Sortie(0, b"RESULT:{}")]))
    assert EP.run_sandbox_tests("def f(x):\n    return x\n", cas)["status"] == "SANDBOX_NO_RESULT" and len(appels) == 2
    appels.clear()
    import hashlib                                                                        # QUALIFICATION-02 : le rapport nomme le candidat exécuté, sinon il n'est pas retenu
    bon = Sortie(0, b'RESULT:{"load_error": null, "results": [{"name": "a", "valeur": 1, "fidele": true}], "candidat_sha256": "' + hashlib.sha256(b"def f(x):\n    return x\n").hexdigest().encode() + b'"}')
    monkeypatch.setattr(subprocess, "run", lancer([Sortie(0xFFFFFFFF), bon]))
    assert EP.run_sandbox_tests("def f(x):\n    return x\n", cas)["status"] == "ALL_PASS" and len(appels) == 2
    monkeypatch.setattr(subprocess, "run", lancer([bon]))                                  # le même rapport pour un autre candidat
    assert EP.run_sandbox_tests("def f(x):\n    return 0\n", cas)["status"] == "SANDBOX_NO_RESULT"
    appels.pop()
    appels.clear()
    monkeypatch.setattr(subprocess, "run", lancer([Sortie(1), bon]))                                    # tout autre échec : aucune nouvelle tentative
    assert EP.run_sandbox_tests("def f(x):\n    return x\n", cas)["status"] == "SANDBOX_NO_RESULT" and len(appels) == 1


def test_construct_stops_before_building_when_a_condition_is_missing(tmp_path):
    for b, m, etape in ((_besoin(), None, "COMPOSER LES CAPACITES"), (_besoin(fonctions=["absente"]), MANDAT, "ANALYSER LE CANDIDAT"), (_besoin(specification={"total": "prix * quantite"}), MANDAT, "SPECIFICATION total"),
                        (_besoin(demande={"schema": "OBSIDIA_PRODUCT_REQUEST_V1"}), MANDAT, "CANONICALISER LA DEMANDE")):
        r = U.chaine_construire(b, mandat=m, base=tmp_path, porte=HOLD)
        assert not r["conforme"] and [e["etape"] for e in r["etapes"]][-3] == etape                    # deux étapes finales : contexte et porte
    assert not any(tmp_path.iterdir())
    with pytest.raises(U.ReunificationError):
        U.chaine_construire({"nom": "x"}, mandat=MANDAT, base=tmp_path, porte=HOLD)


# ── registres et harnais récupérés ──
def test_recovered_registers_are_the_conserved_blobs_and_replay_without_a_new_divergence():
    chemins = [x["module"] for x in json.loads((S.CATALOGUE / "LOTS_REUNIFICATION.json").read_text(encoding="utf-8"))["lots"] if x["categorie"] == "REGISTRE_DE_METADONNEES"]
    blobs = S._blobs(chemins)
    assert len(chemins) == 43 and all((S.REPO / c).read_bytes().replace(b"\r\n", b"\n") == blobs[c].replace(b"\r\n", b"\n") for c in chemins)
    r = R.rejouer()
    div = [y["regle"] for x in r["registres"] for y in x["regles"] if y["verdict"] == "DIVERGENCE"]
    assert r["nombre"] == 43 and div == ["REL-CONTROL-PATH-CANDIDATE"] and r["bilan"]["CONFORME"] >= 130


@pytest.mark.parametrize("fichier,nombre", [("B2H1_Q_LAB/test_b2h1_q.py", 22), ("B2H2A_LAB/test_b2h1_q_late_flush.py", 22), ("B2H2A_LAB/test_b2h2.py", 18)])
def test_recovered_b2h_suites_pass_against_the_current_runtime(fichier, nombre, tmp_path):
    p = S.REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_REUNIFICATION_20261213" / fichier
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={tmp_path / 'b'}", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "B2H1_RUNTIME": str(RUNTIME), "PYTHONDONTWRITEBYTECODE": "1"}, cwd=str(tmp_path))
    assert r.returncode == 0 and f"{nombre} passed" in r.stdout, r.stdout[-800:]


# ── état ──
def test_state_is_reproducible_and_claims_no_authorization():
    d = S.construire(json.loads((S.DOSSIER / "REJEU_REGISTRES.json").read_text(encoding="utf-8"))["candidate"])
    for nom, x in d.items():
        assert json.loads((S.DOSSIER / nom).read_text(encoding="utf-8")) == json.loads(json.dumps(x)), nom
    lots = d["ETAT_LOTS.json"]
    assert len(lots["lots"]) == 172 and lots["autorisees"] == 0 and all(x["etat"] in S.ETATS and x["motif"] for x in lots["lots"])
    assert not any(x["etat"] == "AUTORISEE" for x in lots["lots"]) and "A_EXAMINER" not in lots["dispositions"]
    c = d["COUVERTURE_15_27_105.json"]
    assert (len(c["fonctions_commerciales"]), len(c["capacites_techniques"]), c["dispositions_constitutionnelles"]["nombre"]) == (15, 27, 105)
    assert all(len(x["reponses"]) == 8 for x in c["fonctions_commerciales"] + c["capacites_techniques"])
    assert len(d["COLLECTIONS_CLASSEES.json"]["collections"]) == 221
    assert d["CONTRADICTIONS.json"]["arbitrage"].startswith("AUCUN")


# ── CLI ──
def test_cli_chain_seals_its_output_and_never_overwrites(tmp_path):
    a, b, s = tmp_path / "a.py", tmp_path / "b.py", tmp_path / "s.json"
    a.write_text(AVANT, encoding="utf-8")
    b.write_text(AVANT.replace("len(v)", "sum(v)"), encoding="utf-8")
    base = ("reunification", "optimiser", str(a))
    assert _run(tmp_path, *base, str(a), "--fonctions", "f,g", "--objectif", "o", "--sortie", str(s)) == 0
    assert _run(tmp_path, "relire", str(s)) == 0
    assert _run(tmp_path, *base, str(a), "--fonctions", "f,g", "--objectif", "o", "--sortie", str(s)) == 2
    assert _run(tmp_path, *base, str(b), "--fonctions", "f,g", "--objectif", "o") == 2


def test_cli_small_commands_and_refusals(tmp_path, capsys):
    v, e, c = tmp_path / "v.json", tmp_path / "e.json", tmp_path / "c.json"
    v.write_text('{"a":[1,2]}', encoding="utf-8")
    e.write_text('[{"k":1,"t":"x"},{"k":2,"t":"x"}]', encoding="utf-8")
    c.write_text('[{"k":3,"t":"x"},{"autre":1}]', encoding="utf-8")
    assert _run(tmp_path, "reunification", "representer", str(v)) == 0
    assert _run(tmp_path, "reunification", "induire", str(e)) == 0 and _run(tmp_path, "reunification", "induire", str(e), "--candidats", str(c)) == 2
    assert _run(tmp_path, "reunification", "equivalence", "--source", "x/2", "--cible", "x") == 2
    assert _run(tmp_path, "reunification", "lots") == 0 and _run(tmp_path, "reunification", "couverture") == 0 and _run(tmp_path, "reunification", "lois") == 0
    assert _run(tmp_path, "reunification", "analyser", str(tmp_path / "absent.py")) == 2
    assert "172 lots" in capsys.readouterr().out
