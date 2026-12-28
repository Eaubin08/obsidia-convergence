"""P1-METADATA-01 : règles de réconciliation sur un petit dépôt Git jetable, puis contrôle du catalogue réel livré."""
import collections
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import obsidia_p1_functions_cli_v1 as F  # noqa: E402
import obsidia_p1_metadata_governance_v1 as M  # noqa: E402

CORPS = "    total = 0\n    for i, v in enumerate(valeurs):\n        if v > seuil:\n            total += v * i\n        else:\n            total -= v\n    return total\n"
LOI = {"identity": "loi_addition_zero", "status": "QUALIFIED", "domain": "Z"}


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "-c", "core.autocrlf=false", *a], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    d = tmp_path_factory.mktemp("depot")
    git(d, "init", "-q")
    arbres = {
        "P1": {"a.py": "def f(x):\n    return x\n\ndef g(x):\n    return x + 2\n\ndef propre_p1(x):\n    return x\n", "b.py": "def calcul(valeurs, seuil):\n" + CORPS,
               "REG_LAWS.json": {"schema": "R", "laws": [LOI]}, "KIND.json": {"obligations": [{"kind": "formal", "status": "OPEN"}, {"kind": "formal", "status": "PROVED"}]}, "T.json": {"FREEZE": "HOLD"}},
        "CODEX1": {"a.py": 'def f(x):\n    """autre docstring"""\n    return x\n\ndef g(x):\n    return x + 3\n\ndef nouvelle(x):\n    return x * 9\n', "c.py": "def addition(valeurs, seuil):\n" + CORPS,
                   "REG_LAWS.json": {"schema": "R", "laws": [{**LOI, "status": "NOT_QUALIFIED"}]}, "T.json": {"FREEZE": "HOLD", "KX108_ONLY": False}, "casse.json": "{pas du json"},
        "CODEX2": {"REG_LAWS.json": {"schema": "R", "laws": [LOI]}, "CLASSES_EQUIVALENCE.json": {"classes": [{"equivalence_id": "e1", "equivalence_kind": "POLY", "domain": "Z^2", "members": ["(x+y)", "(y+(x*1))"]},
                                                                                                                   {"equivalence_id": "e2", "equivalence_kind": "POLY", "domain": "Z^2", "members": ["(x+y)", "(x-y)"]}]}},
        "HISTORIQUE": {"a.py": "def f(x):\n    return x\n"}}
    refs = {}
    for p, fichiers in arbres.items():
        git(d, "checkout", "-q", "--orphan", p.lower())
        subprocess.run(["git", "-C", str(d), "rm", "-rfq", "--cached", "."], capture_output=True)
        for f in d.iterdir():
            if f.name != ".git":
                f.unlink()
        for n, c in fichiers.items():
            (d / n).write_text(c if isinstance(c, str) else json.dumps(c), encoding="utf-8", newline="\n")
        git(d, "add", *fichiers)
        git(d, "commit", "-qm", p)
        refs[p] = "refs/heads/" + p.lower()
    s = M.construire(d, d.parent / "cat", refs)
    return d, d.parent / "cat", s, list(M.lire(d.parent / "cat", "CORRESPONDANCES.jsonl.gz")), refs


def rel(lab, r, texte):
    return [c for c in lab[3] if c["relation"] == r and texte in json.dumps(c, ensure_ascii=False)]


def test_relations_are_distinguished_without_merging_same_names(lab):
    b = lab[2]["bilan"]["CODEX1->P1"]["symboles"]
    assert b["IDENTITE_EXACTE"] == 1 and b["VARIANTE"] == 1                    # f : seule la docstring change ; g : le calcul change
    assert rel(lab, "VARIANTE", "a.py::g") and not rel(lab, "VARIANTE", "a.py::f")
    assert rel(lab, "EQUIVALENCE_CANDIDATE", "c.py::addition")                 # même corps, autre nom : candidat, jamais démontré
    assert rel(lab, "ACQUISITION_MANQUANTE", "a.py::nouvelle") and rel(lab, "COMPLEMENTARITE", "propre_p1")
    assert rel(lab, "CONTRADICTION", "loi_addition_zero")                      # QUALIFIED contre NOT_QUALIFIED : signalé, non tranché


def test_same_law_in_two_perimeters_is_one_object_with_both_provenances(lab):
    obs = [o for o in M.lire(lab[1], "OBJETS.jsonl.gz") if o["id"] == "loi_addition_zero"]
    assert len(obs) == 2                                                       # deux contenus -> deux objets conservés
    assert {frozenset(p for pr in o["provenance"] for p in pr["chemins"]) for o in obs} == {frozenset({"P1", "CODEX2"}), frozenset({"CODEX1"})}
    assert all("objectif" in o["absents"] for o in obs)                        # une métadonnée absente est déclarée absente


def test_registry_record_absent_from_p1_is_reported_even_if_its_name_is_known(lab):
    m = [c for c in rel(lab, "ACQUISITION_MANQUANTE", "loi_addition_zero") if c["portee"] == "OBJET"]
    assert len(m) == 1 and m[0]["de"]["perimetres"] == ["CODEX1"] and m[0]["preuve"]["identite_connue_de_P1_avec_un_autre_contenu"] is True


def test_repeated_field_is_never_used_as_identity(lab):
    obs = [o for o in M.lire(lab[1], "OBJETS.jsonl.gz") if o["nature"] == "OBLIGATION_FORMELLE"]
    assert len(obs) == 2 and all(o["id"] is None for o in obs) and not rel(lab, "CONTRADICTION", "formal")


def test_equivalence_is_demonstrated_only_when_recomputed(lab):
    assert len(rel(lab, "EQUIVALENCE_DEMONTREE", "CLASSES_EQUIVALENCE")) == 1
    faux = rel(lab, "EQUIVALENCE_CANDIDATE", "CLASSES_EQUIVALENCE")
    assert len(faux) == 1 and faux[0]["preuve"]["recalcul"] is False
    assert M.polynomes_egaux(["(x+y)", "f(x)"]) is None


def test_omissions_and_diverging_invariants_are_published(lab):
    a = json.loads((lab[1] / "AMBIGUITES.json").read_text(encoding="utf-8"))
    assert [x["motif"] for x in a["documents_illisibles"]] == ["JSON_INVALIDE"]
    assert lab[2]["invariants_divergents"] == {"KX108_ONLY": ["false"]}


def test_build_is_reproducible_and_tampering_is_detected(lab, tmp_path):
    assert M.construire(lab[0], tmp_path / "bis", lab[4])["fichiers"] == lab[2]["fichiers"]
    assert M.verifier(tmp_path / "bis", lab[0]) == (True, [])
    (tmp_path / "bis" / "AMBIGUITES.json").write_text("{}", encoding="utf-8")
    ok, pb = M.verifier(tmp_path / "bis", lab[0])
    assert not ok and pb == ["EMPREINTE_NON_CONFORME:AMBIGUITES.json"]


# ───── catalogue réel livré ─────
CAT = F.CATALOGUE


def test_delivered_catalogue_accounts_for_every_symbol_and_file():
    s = json.loads((CAT / "SYNTHESE.json").read_text(encoding="utf-8"))
    for paire, b in s["bilan"].items():
        if paire == "registres":
            continue
        source = paire.split("->")[0]
        y = b["symboles"]
        assert sum(v for k, v in y.items() if not k.startswith("dont_") and k not in ("COMPLEMENTARITE", "INFORMATION_INSUFFISANTE")) == s["symboles_par_perimetre"][source], paire
        assert sum(b["fichiers"].values()) == s["sources"][source]["fichiers"], paire
    assert s["invariants"]["fusion_effectuee"] is False and s["invariants"]["FREEZE"] == "HOLD" and s["invariants_divergents"] == {}


def test_delivered_catalogue_keeps_modification_steps_as_proposals():
    lots = json.loads((CAT / "LOTS_REUNIFICATION.json").read_text(encoding="utf-8"))["lots"]
    for l in lots:
        assert [l["chaine"][e] for e in M.CHAINE] == ["FAIT"] * 3 + ["PROPOSITION_NON_AUTORISEE"] * 4 + ["HOLD"]


def test_delivered_catalogue_reports_every_object_without_p1_provenance():
    absents = {o["uid"] for o in M.lire(CAT, "OBJETS.jsonl.gz") if not any("P1" in pr["chemins"] for pr in o["provenance"])}
    signales = {c["de"]["uid"] for c in M.lire(CAT, "CORRESPONDANCES.jsonl.gz") if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "OBJET"}
    assert absents == signales and len(absents) > 0


def test_delivered_catalogue_uids_are_unique_and_relations_resolve():
    uids = collections.Counter(x["uid"] for f in ("OBJETS.jsonl.gz", "SYMBOLES.jsonl.gz") for x in M.lire(CAT, f))
    assert max(uids.values()) == 1
    for c in M.lire(CAT, "CORRESPONDANCES.jsonl.gz"):
        assert c["relation"] in M.RELATIONS
        for cote in ("de", "vers"):
            assert c[cote].get("uid") is None or c[cote]["uid"] in uids


def test_cli_consults_the_catalogue_and_refuses_unknown_items(tmp_path, capsys):
    run = lambda *a: F.main(["--base", str(tmp_path), "metadonnees", *a])
    assert run("synthese") == 0 and "aucune fusion" in capsys.readouterr().out
    assert run("chercher", "SC-0bf9d50ffc571450a42e", "--nature", "CONTRAINTE") == 0
    assert run("voir", "OBJ-inexistant") == 2 and run("chercher", "zzz_introuvable_zzz") == 2 and run("lots", "--categorie", "X") == 2


def test_cli_reads_native_record_back_from_git(tmp_path, capsys):
    if subprocess.run(["git", "-C", str(F.REPO), "rev-parse", "-q", "--verify", M.REF + "codex1"], capture_output=True).returncode:
        pytest.skip("références locales refs/conservation/metadata-01/* absentes de ce clone")
    uid = next(o["uid"] for o in M.lire(CAT, "OBJETS.jsonl.gz") if o["id"] == "SC-0bf9d50ffc571450a42e")
    assert F.main(["--base", str(tmp_path), "metadonnees", "voir", uid]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["empreinte_verifiee_a_la_source"] is True and d["enregistrement_natif"]["constraint_id"] == "SC-0bf9d50ffc571450a42e"
