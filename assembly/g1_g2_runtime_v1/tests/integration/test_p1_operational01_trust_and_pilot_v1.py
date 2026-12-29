"""P1-OPERATIONAL-01 (§01, §02) : emplacement de confiance sans lire de clé ; conservation lue par le pilote sans affirmer plus que ce qui est vérifié."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import obsidia_p1_internal_pilot_v1 as P
import obsidia_p1_trust_location_v1 as TL
from scripts import obsidia_p1_functions_cli_v1 as F

RT = Path(__file__).resolve().parents[2]


@pytest.fixture
def maison(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData" / "Local"))
    monkeypatch.delenv(TL.VARIABLE, raising=False)
    return tmp_path


def _garnir(r):
    for c in TL.ELEMENTS.values():
        (r / c).parent.mkdir(parents=True, exist_ok=True)
        (r / c).write_bytes(b"SYNTHETIQUE")


def test_ordre_de_recherche_et_isolement_respecte(maison, monkeypatch):
    assert TL.localiser() == (maison / "AppData" / "Local", "HISTORIQUE")
    _garnir(maison / "ObsidiaP1Confiance")
    assert TL.localiser()[1] == "DEDIE" and TL.verifier()["rejouable"] and TL.verifier()["cle_lue"] is False
    monkeypatch.setenv("LOCALAPPDATA", str(maison / "vide"))                  # démonstration ou essai isolé : le vrai dossier ne doit pas réapparaître
    assert TL.localiser() == (maison / "vide", "HISTORIQUE") and not TL.verifier()["rejouable"]
    monkeypatch.setenv(TL.VARIABLE, str(maison / "ailleurs"))
    assert TL.localiser() == (maison / "ailleurs", "CONFIGURE")


def test_chaque_element_compte_et_les_mauvais_emplacements_sont_refuses(maison):
    r = maison / "c"
    _garnir(r)
    for c in TL.ELEMENTS.values():
        (r / c).rename(r / "ote")
        assert not TL.verifier(r)["rejouable"]
        (r / "ote").rename(r / c)
    (maison / "depot" / ".git").mkdir(parents=True)
    assert TL.verifier(maison / "depot" / "x")["ecarts"] == ["DANS_UN_DEPOT_GIT"] and TL.verifier(maison / "AppData" / "x")["ecarts"] == ["DANS_APPDATA"] and TL.verifier(Path("relatif"))["ecarts"][0] == "CHEMIN_NON_ABSOLU"
    with pytest.raises(ValueError, match="EMPLACEMENT_REFUSE"):
        TL.preparer(maison / "depot" / "x")


@pytest.mark.skipif(os.name != "nt", reason="jonctions et permissions Windows")
def test_dossier_prepare_vide_reserve_et_jonction_refusee(maison):
    x = TL.preparer(maison / "reserve")
    assert x["permissions"] == {"restreint": True, "heritage": False, "comptes_etrangers": 0} and list((maison / "reserve").iterdir()) == []
    (maison / "ordinaire").mkdir()
    assert TL.permissions(maison / "ordinaire")["restreint"] is False
    (maison / "reserve" / "f").write_text("x")
    with pytest.raises(ValueError, match="DOSSIER_NON_VIDE"):
        TL.preparer(maison / "reserve")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(maison / "lien"), str(maison / "ordinaire")], check=True, capture_output=True)
    assert "CHEMIN_REDIRIGE" in TL.verifier(maison / "lien")["ecarts"]


def test_le_chargeur_inchange_recoit_l_emplacement_choisi(maison):
    """Clé synthétique illisible au bon endroit : le chargeur la TROUVE et refuse, au lieu de conclure à son absence."""
    _garnir(maison / "c")
    code = "import sys;sys.path.insert(0,sys.argv[1])\nfrom periphery.world_calls.k1_dpapi_bootstrap import load_k1_dpapi_key_text as f\ntry: print('ABSENTE' if f() is None else 'LUE')\nexcept Exception as e: print('REFUSEE')"
    lancer = lambda env: subprocess.run([sys.executable, "-c", code, str(RT)], env=env, capture_output=True, text=True).stdout.strip()  # noqa: E731
    env = TL.environnement(maison / "c")
    assert not [k for k in env if k.upper().startswith("OBSIDIA_") and k != TL.VARIABLE]
    if os.name == "nt":
        assert (lancer(env), lancer({**env, "LOCALAPPDATA": str(maison / "rien")})) == ("REFUSEE", "ABSENTE")


def test_chemin_scelle_relocalise_sans_relacher_l_empreinte(maison, monkeypatch):
    monkeypatch.setenv(TL.VARIABLE, str(maison / "c"))
    _garnir(maison / "c")
    ancien = rf"C:\Ancien\Obsidia\p1_native_pre\{TL.PRE}\candidate.patch"
    assert TL.relocaliser(ancien) == TL.magasin_pre() / "candidate.patch"
    assert TL.relocaliser(r"C:\Autre\candidate.patch") == Path(r"C:\Autre\candidate.patch")
    assert TL.relocaliser(rf"C:\x\{TL.PRE}\..\..\secret") == Path(rf"C:\x\{TL.PRE}\..\..\secret")
    s = (RT / "scripts" / "obsidia_build_pre_approval_cli_v1.py").read_text(encoding="utf-8")
    i = s.index("source = relocaliser(source)")
    assert "if not enforce_expiry:" in s[i - 260:i] and "!= request[hash_field]" in s[i:i + 260]      # relecture seulement, même empreinte exigée


# ═════════ pilote ═════════
def _git(d, *a):
    subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", "-c", "core.autocrlf=false", "-C", str(d), *a], check=True, capture_output=True)


@pytest.fixture
def depot(tmp_path):
    d = tmp_path / "chantier-un"
    d.mkdir()
    _git(d, "init", "-q", "-b", "main")
    for n in ("a.txt", "b.txt", "c.txt"):
        (d / n).write_bytes(b"depart")
    _git(d, "add", "."), _git(d, "commit", "-qm", "0")
    (d / "a.txt").write_bytes(b"version gardee"), (d / "nouveau.txt").write_bytes(b"12345"), _git(d, "add", "."), _git(d, "commit", "-qm", "garde")
    _git(d, "update-ref", "refs/conservation/essai", "HEAD"), _git(d, "update-ref", "refs/remotes/origin/conservation/essai", "HEAD"), _git(d, "reset", "-q", "--hard", "HEAD~1")
    (d / "a.txt").write_bytes(b"version gardee"), (d / "b.txt").write_bytes(b"jamais garde"), (d / "nouveau.txt").write_bytes(b"54321"), (d / "seul.txt").write_bytes(b"x")
    return d


def _acquis(d, **x):
    o = P.observer(str(d), sessions=False)
    return o, P.acquis(o, str(d), documents=d / "rien", courant="main", **x)


def test_reference_de_conservation_reconnue_par_identite_de_contenu(depot):
    o, q = _acquis(depot)
    c = {x["fichier"]: x for x in q["conservation"]["chantier-un"]}
    assert (c["a.txt"]["correspondance"], c["a.txt"]["lieux"], c["a.txt"]["locale"], c["a.txt"]["distante"]) == ("CONTENU_IDENTIQUE", ["REFERENCE_DE_CONSERVATION"], True, True)
    assert c["b.txt"]["correspondance"] == "NON_ETABLIE" and {x["fichier"]: x["deja_garde"] for x in q["suspendus"]["chantier-un"]} == {"a.txt": "refs/conservation/essai", "b.txt": None}
    a = P.avancement({"id": "mettre-a-l-abri-le-travail-non-commite", "sujets": ["chantier-un"]}, q, {})
    assert (a["statut"], a["a_traiter"]) == ("PARTIELLEMENT_EFFECTUE", ["chantier-un:b.txt"]) and a["conservation"]["par_lieu"]["REFERENCE_DE_CONSERVATION"] == 1


def test_sans_lire_le_contenu_aucune_identite_n_est_affirmee(depot, monkeypatch):
    o = P.observer(str(depot), sessions=False)
    lus = []
    vrai = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: lus.append(p.name) or vrai(p))
    q = P.acquis(o, str(depot), documents=depot / "rien", courant="main", lire_contenu=False, non_suivis=True)
    assert lus == [] and {x["correspondance"] for x in q["conservation"]["chantier-un"]} == {"NOM_ET_TAILLE", "NON_ETABLIE"}
    n = q["non_suivis"]["chantier-un"]
    assert (n["fichiers"], n["nom_et_taille"], n["non_etablie"], n["contenu_identique"]) == (2, 1, 1, 0) and n["exemples_non_etablis"] == ["seul.txt"]      # nouveau.txt : même taille, autre contenu — jamais dit identique
    a = P.avancement({"id": "mettre-a-l-abri-le-travail-non-commite", "sujets": ["chantier-un"]}, q, {})
    assert a["statut"] == "NON_ETABLI" and a["fait"] == 0


def test_un_depot_imbrique_est_compte_et_non_passe_sous_silence(depot):
    (depot / "dedans").mkdir()
    _git(depot / "dedans", "init", "-q"), (depot / "dedans" / "f.txt").write_text("x"), _git(depot / "dedans", "add", "."), _git(depot / "dedans", "commit", "-qm", "0")
    (depot / "été.txt").write_text("x")
    n = _acquis(depot, lire_contenu=False, non_suivis=True)[1]["non_suivis"]["chantier-un"]
    assert (n["fichiers"], n["depots_imbriques_non_examines"], n["illisibles"]) == (3, 1, 0)


def test_archive_par_index_ne_vaut_jamais_preuve_de_contenu(depot):
    ar = [{"nom": "archive-fictive", "distante": True, "fichiers": [["b.txt", 12]]}]
    q = _acquis(depot, archives=ar)[1]
    b = next(x for x in q["conservation"]["chantier-un"] if x["fichier"] == "b.txt")
    assert (b["correspondance"], b["lieux"], b["locale"], b["distante"]) == ("NOM_ET_TAILLE", ["ARCHIVE"], False, True)
    a = P.avancement({"id": "mettre-a-l-abri-le-travail-non-commite", "sujets": ["chantier-un"]}, q, {})
    assert a["non_etabli"] == 1 and a["restant"] == 0


def test_le_pilote_ne_modifie_rien(depot):
    e = lambda: (subprocess.run(["git", "-C", str(depot), "status", "--porcelain"], capture_output=True).stdout, subprocess.run(["git", "-C", str(depot), "for-each-ref"], capture_output=True).stdout, (depot / ".git" / "index").read_bytes())  # noqa: E731
    a = e()
    _acquis(depot, non_suivis=True)
    assert e() == a and json.dumps(P.AUTORITE["mode"]) == '"READ_AND_PROPOSE"'
    with pytest.raises(PermissionError):
        F._git_ro(str(depot), "update-ref", "refs/heads/x", "HEAD")
