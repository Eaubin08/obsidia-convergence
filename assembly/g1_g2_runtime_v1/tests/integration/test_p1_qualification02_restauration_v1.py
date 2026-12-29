"""P1-QUALIFICATION-02, lot 4 : retour en arrière SANS passer par `restaurer` (copie brute). Ce qui est détecté avec le seul état local, et ce qui ne peut pas l'être."""
import shutil

import pytest
from test_p1_functional01_service_v1 import A, M, Banc, L, S, b  # noqa: F401

ADA = "principal:alpha:ada"


def _copier(source, cible):
    cible.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, cible)


def _vieille_base_remise(b, tmp_path):
    """La base est sauvée par simple copie, ada est révoqué, puis la vieille base est recopiée par-dessus (service arrêté)."""
    lab = L.Laboratoire(b.s)
    lab.session(A, "actor:ada")
    base, dossier = b.s.magasin.chemin, b.s.dossier
    _copier(base, tmp_path / "vieille.db")
    lab.revoquer(ADA)
    b("lin", "preuves.journal")
    for f in (base.with_name(base.name + "-wal"), base.with_name(base.name + "-shm")):
        f.unlink(missing_ok=True)
    _copier(tmp_path / "vieille.db", base)
    return lab, S.Service(dossier, magasin=base, horloge=b.s.horloge)


def test_une_vieille_base_recopiee_ne_rend_pas_ses_droits_a_une_identite_revoquee(b, tmp_path):
    lab, s = _vieille_base_remise(b, tmp_path)
    assert s.magasin.meta("restauration")["etat"] == "A_RECONNAITRE"
    with pytest.raises(S.Refus, match="ETAT_RESTAURE_NON_RECONNU"):
        s.ouvrir_session(lab.preuve(A, "actor:ada", s.defi()["defi"]))
    with pytest.raises(S.Refus, match="ETAT_RESTAURE_NON_RECONNU"):
        s.appeler(s.operateur(A, "actor:ada"), "mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()})
    assert s.appeler(s.operateur(A, "actor:ada"), "preuves.journal")          # l'exploitant local lit toujours


def test_un_dossier_copie_ailleurs_est_dit_non_reconnu(b, tmp_path):
    lab = L.Laboratoire(b.s)
    lab.session(A, "actor:ada")
    shutil.copytree(b.s.dossier, tmp_path.parent / (tmp_path.name + "_ailleurs"))
    s = S.Service(tmp_path.parent / (tmp_path.name + "_ailleurs"), horloge=b.s.horloge)
    assert s.magasin.meta("restauration")["etat"] == "A_RECONNAITRE"


def test_un_redemarrage_ordinaire_n_est_pas_pris_pour_un_retour_en_arriere(b):
    lab = L.Laboratoire(b.s)
    lab.session(A, "actor:ada")
    for _ in range(3):
        b.redemarrer()
    assert b.s.magasin.meta("restauration") is None
    assert lab and b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())


def test_limite_image_complete(b, tmp_path):
    """Dit tel quel : sans source extérieure (témoin), une image de TOUT le dossier remise à sa place est indiscernable."""
    lab = L.Laboratoire(b.s)
    lab.session(A, "actor:ada")
    d = b.s.dossier
    shutil.copytree(d, tmp_path.parent / (tmp_path.name + "_image"))
    lab.revoquer(ADA)
    b("lin", "preuves.journal")
    shutil.rmtree(d)
    shutil.copytree(tmp_path.parent / (tmp_path.name + "_image"), d)
    assert S.Service(d, horloge=b.s.horloge).magasin.meta("restauration") is None
