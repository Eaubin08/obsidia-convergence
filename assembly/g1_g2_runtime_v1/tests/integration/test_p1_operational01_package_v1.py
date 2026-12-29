"""P1-OPERATIONAL-01 (O08) : paquet reproductible, installé, mis à jour, retiré. Le dépôt d'essai est minuscule ; l'installation réelle est rejouée par `obsidia_p1_operational01_runs_v1.py installation`."""
from __future__ import annotations

import subprocess
import zipfile
from pathlib import Path

import pytest

import obsidia_p1_package_v1 as PQ

RT = Path(__file__).resolve().parents[2]


def _git(d, *a):
    return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", "-c", "core.autocrlf=false", "-C", str(d), *a], check=True, capture_output=True).stdout.decode().strip()


@pytest.fixture
def depot(tmp_path):
    d = tmp_path / "depot"
    rt = d / PQ.RT
    (rt / "tests").mkdir(parents=True)
    _git(d.parent, "init", "-q", str(d))
    (rt / "obsidia_p1_cli_v1.py").write_bytes(b"print('un')\n"), (rt / "tests" / "t.py").write_bytes(b"x"), (rt / "a.txt").write_bytes(b"ligne\r\nautre\n")
    _git(d, "add", "."), _git(d, "commit", "-qm", "1")
    un = _git(d, "rev-parse", "HEAD")
    (rt / "obsidia_p1_cli_v1.py").write_bytes(b"print('deux')\n"), _git(d, "add", "."), _git(d, "commit", "-qm", "2")
    return d, un


def _p(r):
    return subprocess.run(["python", str(r / "p1.py")], capture_output=True, text=True).stdout.strip()


def test_meme_commit_memes_octets_et_dossier_de_travail_ignore(depot, tmp_path):
    d, un = depot
    a = PQ.construire(d, tmp_path / "1.zip")
    (d / PQ.RT / "obsidia_p1_cli_v1.py").write_text("print('non committe')")
    b = PQ.construire(d, tmp_path / "2.zip")
    assert a["sha256"] == b["sha256"] and a["sha256"] != PQ.construire(d, tmp_path / "3.zip", commit=un)["sha256"]
    m = PQ.lire_paquet(tmp_path / "1.zip")
    assert not any("/tests/" in n for n in m["fichiers"]) and m["schemas_lisibles"] == [1] and m["autorisation_de_production"] is False
    with pytest.raises(PQ.PaquetRefuse, match="DEJA_PRESENT"):
        PQ.construire(d, tmp_path / "1.zip")


@pytest.mark.parametrize("geste,code", [("ajoute", "CONTENU_DIFFERENT"), ("change", "FICHIER_ALTERE"), ("sort", "CONTENU_DIFFERENT"), ("manifeste", "MANIFESTE_ALTERE"), ("vide", "PAQUET_ILLISIBLE")])
def test_paquet_altere_refuse_avant_de_rien_ecrire(depot, tmp_path, geste, code):
    PQ.construire(depot[0], tmp_path / "1.zip")
    with zipfile.ZipFile(tmp_path / "1.zip") as s, zipfile.ZipFile(tmp_path / "x.zip", "w") as z:
        for n in s.namelist() if geste != "vide" else []:
            b = s.read(n)
            z.writestr(n, b.replace(b'"requis"', b'"requi2"') if geste == "manifeste" and n.startswith("MANIF") else b + b"#" if geste == "change" and n.endswith("cli_v1.py") else b)
        if geste in ("ajoute", "sort"):
            z.writestr("ajout.py" if geste == "ajoute" else "../ailleurs.py", "x")
    with pytest.raises(PQ.PaquetRefuse, match=code):
        PQ.installer(tmp_path / "x.zip", tmp_path / "P1")
    assert not (tmp_path / "P1").exists() and not (tmp_path / "ailleurs.py").exists()


def test_mise_a_jour_interrompue_puis_reprise_retour_et_retrait(depot, tmp_path):
    d, un = depot
    PQ.construire(d, tmp_path / "1.zip", commit=un), PQ.construire(d, tmp_path / "2.zip")
    r = tmp_path / "P1"
    PQ.installer(tmp_path / "1.zip", r)
    (r / "donnees" / "labo" / "moi.txt").write_text("à moi")
    assert _p(r) == "un"

    def tomber(n):
        if n == "DEPLIE":
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        PQ.mettre_a_jour(tmp_path / "2.zip", r, apres=tomber)
    assert PQ.etat(r)["etat"] == "MISE_A_JOUR_INTERROMPUE" and _p(r) == "un"
    assert PQ.mettre_a_jour(tmp_path / "2.zip", r)["etapes"][-1] == "BASCULE" and _p(r) == "deux" and PQ.etat(r)["etat"] == "CONFORME"
    assert PQ.mettre_a_jour(tmp_path / "2.zip", r)["etat"] == "DEJA_A_JOUR"
    assert PQ.revenir(r)["etat"] == "REVENU" and _p(r) == "un"
    with pytest.raises(PQ.PaquetRefuse, match="AUCUNE_VERSION_PRECEDENTE"):
        PQ.revenir(r)
    f = next((r / "versions").rglob("a.txt"))
    f.write_text("retouché par une personne")
    x = PQ.desinstaller(r)
    assert f.read_text() == "retouché par une personne" and len(x["conserves"]) == 1 and (r / "donnees" / "labo" / "moi.txt").read_text() == "à moi" and not (r / "p1.py").exists()


def test_precondition_absente_nommee(depot, tmp_path, monkeypatch):
    PQ.construire(depot[0], tmp_path / "1.zip")
    monkeypatch.setitem(PQ.REQUIS, "module_absent", "essai")
    PQ.construire(depot[0], tmp_path / "2.zip")
    with pytest.raises(PQ.PaquetRefuse, match="PRECONDITIONS_ABSENTES:module_absent"):
        PQ.installer(tmp_path / "2.zip", tmp_path / "P1")


def test_documents_lus_embarques_et_traces_ecartees(depot, tmp_path):
    """Un gros document n'entre que si le code le nomme ; les traces de sessions et le corpus de recherche n'entrent jamais, et le manifeste le dit."""
    d, _ = depot
    q = "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/QUARANTAINE/data/native_memory/session.json"
    for n, b in {"P1_CONSOLIDATION/07_VALIDATION/LOT/petit.json": b"{}", "P1_CONSOLIDATION/07_VALIDATION/LOT/gros_nomme.json": b"x" * (PQ.GROS + 1), "P1_CONSOLIDATION/07_VALIDATION/LOT/gros_ignore.json": b"x" * (PQ.GROS + 1), q: b"{}", next(iter(PQ.JAMAIS)) + "a.json": b"{}", "imports/noyau.py": b"x", PQ.RT + "/b.py": b"F = 'gros_nomme.json'"}.items():
        (d / n).parent.mkdir(parents=True, exist_ok=True)
        (d / n).write_bytes(b)
    _git(d, "add", "."), _git(d, "commit", "-qm", "3"), PQ.construire(d, tmp_path / "1.zip")
    m = PQ.lire_paquet(tmp_path / "1.zip")
    assert {n.rsplit("/", 1)[1] for n in m["fichiers"] if not n.startswith(PQ.RT)} == {"petit.json", "gros_nomme.json"}
    assert m["documents_non_embarques"]["nombre"] == 3 and [n.rsplit("/", 1)[1] for n in m["documents_non_embarques"]["autres"]] == ["gros_ignore.json"]


def test_chemin_trop_long_refuse_avant_de_deplier(depot, tmp_path, monkeypatch):
    PQ.construire(depot[0], tmp_path / "1.zip")
    monkeypatch.setattr(PQ, "_chemins_longs", lambda: False)
    r = tmp_path / ("x" * 200)
    with pytest.raises(PQ.PaquetRefuse, match="CHEMIN_TROP_LONG"):
        PQ.installer(tmp_path / "1.zip", r)
    assert not list(r.glob("versions/*"))
