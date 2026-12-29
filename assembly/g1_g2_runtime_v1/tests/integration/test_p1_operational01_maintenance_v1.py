"""P1-OPERATIONAL-01 (O07) : version du schéma, migration interrompue ou non, retour arrière sans rendre une autorité retirée."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import obsidia_p1_service_backup_v1 as SB
import obsidia_p1_service_lab_v1 as L
import obsidia_p1_service_maintenance_v1 as MT
from obsidia_p1_client_service_v1 import Service
from obsidia_p1_service_store_v1 import VERSION, Magasin, Refus

RT = Path(__file__).resolve().parents[2]


@pytest.fixture
def s(tmp_path):
    s = Service(tmp_path / "s", horloge=L.Horloge())
    L.etablir(s, "org:alpha")
    s.appeler(s.operateur("org:alpha", "actor:ada"), "mission.creer", {"mission_ref": "mission:relecture", "workflow": L.workflow_simple()})
    return s


def _vieillir(s):
    """La base telle que la laissait FUNCTIONAL-03 : ni index ni numéro."""
    c = sqlite3.connect(s.magasin.chemin)
    c.execute("DROP INDEX p1c_objets_volume"), c.execute("DELETE FROM p1c_meta WHERE cle='schema'"), c.commit(), c.close()


def test_base_neuve_a_jour_et_base_ancienne_lisible_sans_etre_modifiee(s):
    assert MT.etat(s)["migration"] == "A_JOUR" and s.magasin.version() == VERSION == 2
    _vieillir(s)
    t = Service(s.dossier, horloge=s.horloge)
    e = MT.etat(t)
    assert (e["schema_de_la_base"], e["migration"], e["integre"]) == (1, "POSSIBLE", True)
    assert t.appeler(t.operateur("org:alpha", "actor:ada"), "mission.avancer", {"mission_ref": "mission:relecture"})["statut"] == "OK" and t.magasin.version() == 1


def test_base_plus_recente_refusee_avant_toute_ecriture(s):
    s.magasin.meta("schema", {"version": 99})
    avant = s.magasin.chemin.read_bytes()
    with pytest.raises(Refus, match="SCHEMA_INCOMPATIBLE"):
        Service(s.dossier)
    assert s.magasin.chemin.read_bytes() == avant


def test_migration_puis_descente_conservent_missions_et_preuves(s, tmp_path):
    _vieillir(s)
    q = s.operateur("org:alpha", "actor:ada")
    j = s.appeler(q, "preuves.verifier")["resultat"]
    SB.sauvegarder(s, tmp_path / "b1")
    r = MT.migrer(s, tmp_path / "b1")
    assert r["statut"] == "MIGREE" and r["contenu_identique"] and MT.migrer(s, tmp_path / "b1")["statut"] == "DEJA_A_JOUR"
    assert s.appeler(q, "mission.lire", {"mission_ref": "mission:relecture"})["resultat"]["etat"] and s.appeler(q, "preuves.verifier")["resultat"].keys() == j.keys()
    with pytest.raises(Refus, match="SAUVEGARDE_D_UN_AUTRE_ETAT"):
        MT.migrer(s, tmp_path / "b1", vers=1)                                 # l'état a avancé depuis : cette sauvegarde ne le protège plus
    SB.sauvegarder(s, tmp_path / "b2")
    assert MT.migrer(s, tmp_path / "b2", vers=1)["statut"] == "REDESCENDUE" and [(x["de"], x["vers"]) for x in MT.etat(s)["maintenance"]] == [(1, 2), (2, 1)]


def test_migration_tuee_en_plein_milieu_n_a_pas_eu_lieu(s, tmp_path):
    _vieillir(s)
    SB.sauvegarder(s, tmp_path / "b")
    code = ("import sys,os;sys.path[:0]=[r'%s',r'%s'];import obsidia_p1_service_maintenance_v1 as MT;from obsidia_p1_client_service_v1 import Service\n"
            "MT.migrer(Service(r'%s'),r'%s',pendant=lambda n:os._exit(9))") % (RT, RT / "scripts", s.dossier, tmp_path / "b")
    assert subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONUTF8": "1"}).returncode == 9
    e = MT.etat(s)
    assert (e["schema_de_la_base"], e["integre"], e["maintenance"]) == (1, True, None)
    assert MT.migrer(s, tmp_path / "b")["statut"] == "MIGREE"


def test_migration_refusee_si_un_travailleur_vit(s, tmp_path):
    import time
    _vieillir(s)
    s.magasin.battre("travailleur:x", {}, time.time())
    SB.sauvegarder(s, tmp_path / "b")
    with pytest.raises(Refus, match="TRAVAILLEURS_ACTIFS"):
        MT.migrer(s, tmp_path / "b")


def test_revenir_ne_rend_pas_un_acces_retire(s, tmp_path):
    p = L.principal_de("org:alpha", "actor:noe")
    lab = L.Laboratoire(s)
    s.fixer_quotas("org:alpha", missions_ouvertes=3)
    SB.sauvegarder(s, tmp_path / "b")
    s.inscrire("org:alpha", p, "actor:noe", ["LIRE"], actif=False)            # retrait POSTÉRIEUR à la sauvegarde
    lab.revoquer(L.principal_de("org:alpha", "actor:mia"))
    r = MT.revenir(s, tmp_path / "b", tmp_path / "retour")
    assert r["report_d_autorite"]["etat"] == "REPORTE" and r["report_d_autorite"]["par_genre"] == {"client": 1, "revocations": 1} and r["etat_quitte"] == "CONSERVE"
    t = Service(tmp_path / "retour", horloge=s.horloge)
    with pytest.raises(Refus, match="ACCES_REFUSE"):
        t.operateur("org:alpha", "actor:noe")
    assert L.principal_de("org:alpha", "actor:mia") in t.magasin.confiance(next(iter(_emetteurs(t))))[1]["revoked_principal_refs"]
    q = t.operateur("org:alpha", "actor:ada")
    with pytest.raises(Refus, match="ETAT_RESTAURE_NON_RECONNU"):
        t.appeler(q, "mission.avancer", {"mission_ref": "mission:relecture"})
    SB.reconnaitre(t, par="operateur:local", sans_temoin="essai")
    assert t.appeler(q, "mission.avancer", {"mission_ref": "mission:relecture"})["statut"] == "OK"
    with pytest.raises(Refus, match="REPORT_HORS_RESTAURATION"):
        MT.reporter_autorite(s.magasin, t.magasin, s.horloge)


def _emetteurs(s):
    with s.magasin.tx() as c:
        return [r[0] for r in c.execute("SELECT emetteur FROM p1c_confiance")]


def test_etat_quitte_illisible_ou_divergent_rien_n_est_suppose(s, tmp_path):
    SB.sauvegarder(s, tmp_path / "b")
    s.inscrire("org:alpha", "principal:alpha:zoe", "actor:zoe", ["LIRE"])
    c = sqlite3.connect(s.magasin.chemin)
    c.execute("DROP TRIGGER p1c_journal_UPDATE"), c.execute("UPDATE p1c_journal SET corps=replace(corps,'actor:ada','actor:lin') WHERE corps LIKE '%actor:ada%'"), c.commit(), c.close()
    r = MT.revenir(s, tmp_path / "b", tmp_path / "r")["report_d_autorite"]
    assert r["etat"] == "NON_ETABLI" and "à refaire par une personne" in r["consequence"]


def test_volume_mesure_le_cout_d_une_ecriture_ne_suit_plus_le_volume(tmp_path):
    m = Magasin(tmp_path / "a.db")
    with m.tx() as c:
        plan = " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN SELECT COUNT(*),COALESCE(SUM(LENGTH(CAST(corps AS BLOB))),0) FROM p1c_objets WHERE org=?", ("org:a",)))
    assert "COVERING INDEX p1c_objets_volume" in plan
