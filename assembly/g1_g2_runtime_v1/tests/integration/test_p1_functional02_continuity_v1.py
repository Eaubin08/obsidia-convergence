"""P1-FUNCTIONAL-02 : témoin portable (C26, même poste donc NON indépendant), sauvegarde, restauration, états anciens. Clés d'essai éphémères."""
import json
import shutil
import sqlite3
import subprocess
import sys

import pytest
from test_p1_functional02_scheduler_v1 import LOT, ROOT, A, Banc, O, S, chaine

import obsidia_p1_service_backup_v1 as SB
import obsidia_p1_witness_registry_v1 as W
import p1_temoin_portable_v1 as TP


class Monde(Banc):
    def __init__(self, d):
        super().__init__(d / "service")
        self.base = d
        self.r = W.Registre(self.s.magasin, self.h)

    def temoin(self, nom="un", reconnu=True):
        t = TP.Temoin.initialiser(self.base / nom, "temoin:" + nom)
        self.r.declarer(t.fiche())
        reconnu and self.r.reconnaitre("temoin:" + nom)
        return t

    def ancrer(self, t):
        d = self.r.demande()
        return self.r.enregistrer(t.recevoir(d), d)


@pytest.fixture
def b(tmp_path):
    return Monde(tmp_path)


def _refuse(code, f, *a, **k):
    with pytest.raises((S.Refus, TP.RefusTemoin)) as x:
        f(*a, **k)
    assert (getattr(x.value, "code", None) or str(x.value)).startswith(code), x.value
    return x.value


# ═════════ témoin ═════════
def test_trois_ancres_puis_continuite(b):
    t = b.temoin()
    for i in range(3):
        b.mission(i)
        v = b.ancrer(t)
    assert v["ancres"] == 3 and v["independance"] == "AUCUNE_MEME_POSTE" and v["c26_qualifiee"] is False and v["autorite"] == "NONE"
    assert b.r.fraicheur(t.derniere())["verdict"] == "A_JOUR"
    b.vider()
    f = b.r.fraicheur(t.derniere())
    assert f["verdict"] == "CONTINU" and f["admissible"] and b.r.fraicheur(None) == {"verdict": "INCONNU", "motif": "témoin injoignable", "admissible": False}
    d = b.r.demande()
    assert set(d) == {"schema", "counter", "state_head_sha256", "precedent"} and "alpha" not in json.dumps(d)       # rien d'autre qu'un nombre et une empreinte ne sort


def test_declarations_refusees(b):
    t = b.temoin()
    b.mission(0)
    d = b.r.demande()
    bon = t.recevoir(d)
    _refuse("ANCRE_REFUSEE:WITNESS_SIGNATURE_INVALID", b.r.enregistrer, {**bon, "counter": bon["counter"] + 1}, d)
    _refuse("TEMOIN_INCONNU", b.r.enregistrer, {**bon, "witness_id": "temoin:autre"}, d)
    b.r.enregistrer(bon, d)
    _refuse("ANCRE_REFUSEE:COUNTER_NOT_INCREASING", b.r.enregistrer, bon, d)                                          # rejeu
    b.mission(1)
    d2 = b.r.demande()
    _refuse("ANCRE_REFUSEE:STATE_HEAD_MISMATCH", b.r.enregistrer, bon, d2)
    x = t.recevoir(d2)
    b.mission(2)
    _refuse("ETAT_CHANGE_DEPUIS_LA_DEMANDE", b.r.enregistrer, x, d2)
    b.r.revoquer("temoin:un")
    _refuse("TEMOIN_REVOQUE", b.r.enregistrer, x, d2), _refuse("TEMOIN_REVOQUE", b.r.fraicheur, x)


def test_le_temoin_refuse_seul_recul_divergence_et_rupture(b, tmp_path):
    t = b.temoin()
    b.ancrer(t)
    n = t.derniere()
    dem = lambda c, h="a" * 64, p=None: {"schema": W.DEMANDE, "counter": c, "state_head_sha256": h, "precedent": p}  # noqa: E731
    _refuse("RETOUR_EN_ARRIERE", t.recevoir, dem(n["counter"] - 1)), _refuse("HISTORIQUE_DIVERGENT", t.recevoir, dem(n["counter"])), _refuse("CONTINUITE_ROMPUE", t.recevoir, dem(n["counter"] + 5)), _refuse("DEMANDE_ILLISIBLE", t.recevoir, {**dem(9), "contenu": "x"})
    b.mission(0), b.ancrer(t)
    f = tmp_path / "un" / "etat.json"
    e = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps({**e, "suite": e["suite"][1:]}), encoding="utf-8")
    _refuse("ETAT_DU_TEMOIN_ALTERE", t.derniere)


def test_remplacement_avec_et_sans_continuite(b):
    t, u = b.temoin(), b.temoin("deux", reconnu=False)
    b.mission(0), b.ancrer(t)
    _refuse("TEMOIN_DEJA_ACTIF", b.r.reconnaitre, "temoin:deux")
    assert b.r.remplacer("temoin:un", "temoin:deux", t.derniere())["continuite"] == "DEMONTREE"
    _refuse("TEMOIN_REMPLACE", b.r.fraicheur, t.derniere())
    b.mission(1)
    assert b.ancrer(u)["ancres"] == 1
    b.temoin("trois", reconnu=False)
    assert b.r.remplacer("temoin:deux", "temoin:trois", None)["continuite"] == "ROMPUE_ET_DECLAREE"


def test_historique_reecrit_vu_grace_a_l_ancre(b):
    """Quelqu'un réécrit tout le journal avec des empreintes cohérentes : la chaîne locale est valide, seul le témoin le voit."""
    t = b.temoin()
    b.mission(0), b.ancrer(t), b.mission(1)
    c = sqlite3.connect(b.s.magasin.chemin)
    c.execute("DROP TRIGGER p1c_journal_UPDATE")
    prec = None
    for seq, corps in c.execute("SELECT seq,corps FROM p1c_journal WHERE org=? ORDER BY seq", (A,)).fetchall():
        x = json.loads(corps)
        x["acteur"] = "actor:faux"
        h = S.sha({"org": A, "seq": seq, "corps": x, "precedent": prec})
        c.execute("UPDATE p1c_journal SET corps=?,precedent=?,sha=? WHERE org=? AND seq=?", (S.canon(x), prec, h, A, seq))
        prec = h
    c.commit(), c.close()
    assert b.s.espace(A, "x").journal() and b.r.fraicheur(t.derniere())["verdict"] == "FORK_SUSPECT"


def test_temoin_en_ligne_de_commande(tmp_path):
    def go(*a):
        return subprocess.run([sys.executable, str(ROOT / "p1_temoin_portable_v1.py"), *a], capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    r = go("initialiser", "--dossier", "t", "--id", "temoin:cli")
    assert r.returncode == 0 and set(json.loads(r.stdout)) == {"witness_id", "cle_publique_b64", "poste"} and go("initialiser", "--dossier", "t", "--id", "temoin:cli").returncode == 2 and go("derniere", "--dossier", "t").returncode == 2


# ═════════ sauvegarde et restauration ═════════
def _en_attente(b):
    w = chaine(3)
    w["etapes"][1]["approbation"] = True
    m = b.mission(0, w)
    b.mission(1, apres=[{"mission_ref": m}])
    b.vider()
    return m, b.vue(m)["motif"]["demande_ref"]


def _finir(b, m, d):
    b.t = O.Travailleur(b.s, "travailleur:apres")
    b("lin", "approbation.decider", demande_ref=d, liaison_sha256=b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], choix="APPROUVER", motif="vu")
    b.vider()
    return b.vue(m)["situation"], b.vue(LOT(1))["situation"]


def test_perte_du_service_puis_reprise_au_meme_endroit(b, tmp_path):
    m, d = _en_attente(b)
    avant = b("ada", "mission.historique", mission_ref=m)
    r = SB.sauvegarder(b.s, tmp_path / "sauve")
    shutil.move(b.d, tmp_path / "perdu")
    x = SB.restaurer(tmp_path / "sauve", b.d)
    b.s = S.Service(b.d, horloge=b.h)
    assert x["meme_emplacement"] and x["compteur"] == r["compteur"] and b("ada", "mission.historique", mission_ref=m) == avant
    b.refus("ETAT_RESTAURE_NON_RECONNU", "lin", "approbation.decider", demande_ref=d, liaison_sha256="x", choix="APPROUVER", motif="x")
    assert O.Travailleur(b.s).tour() is None                                                      # l'ordonnanceur n'agit pas non plus
    _refuse("TEMOIN_OU_DECLARATION_REQUIS", SB.reconnaitre, b.s, par="operateur:essai")
    assert SB.reconnaitre(b.s, par="operateur:essai", sans_temoin="panne du disque")["legitimite"] == "DECLAREE_NON_DEMONTREE"
    assert _finir(b, m, d) == ("TERMINEE", "TERMINEE") and b("ada", "preuves.verifier")["objets_verifies"]


def test_restauration_isolee_ne_touche_pas_l_original(b, tmp_path):
    m, d = _en_attente(b)
    SB.sauvegarder(b.s, tmp_path / "sauve")
    assert not SB.restaurer(tmp_path / "sauve", tmp_path / "ailleurs")["meme_emplacement"]
    j = b("ada", "preuves.verifier")["tete"]
    c = Monde.__new__(Monde)
    c.h, c.s = b.h, S.Service(tmp_path / "ailleurs", horloge=b.h)
    SB.reconnaitre(c.s, par="operateur:essai", sans_temoin="essai isolé")
    assert _finir(c, m, d) == ("TERMINEE", "TERMINEE") and b.vue(m)["situation"] == "ATTENTE_APPROBATION"
    assert j in {x["sha"] for x in b("ada", "preuves.journal")} and b.s.magasin.meta("restauration") is None


def test_sauvegarde_ancienne_refusee_par_le_temoin(b, tmp_path):
    t = b.temoin()
    b.ancrer(t)
    SB.sauvegarder(b.s, tmp_path / "vieille")
    b.mission(0), b.ancrer(t), b.vider()
    SB.sauvegarder(b.s, tmp_path / "bonne")
    for nom, verdict in (("vieille", "ROLLBACK_SUSPECTE"), ("bonne", None)):
        SB.restaurer(tmp_path / nom, tmp_path / ("r-" + nom))
        s = S.Service(tmp_path / ("r-" + nom), horloge=b.h)
        _refuse("RESTAURATION_NON_RECONNUE:INCONNU", SB.reconnaitre, s, par="operateur:essai", sans_temoin="je passe outre")   # témoin reconnu mais muet : pas de contournement
        if verdict:
            _refuse("RESTAURATION_NON_RECONNUE:" + verdict, SB.reconnaitre, s, par="operateur:essai", declaration=t.derniere())
        else:
            assert SB.reconnaitre(s, par="operateur:essai", declaration=t.attester(W.Registre(s.magasin, b.h).defi()))["verdict"] == "CONTINU"      # QUALIFICATION-01 : une déclaration nue peut être rejouée


@pytest.mark.parametrize("cas,code", [("octet", "SAUVEGARDE_ALTEREE"), ("absent", "SAUVEGARDE_INCOMPLETE"), ("ajoute", "SAUVEGARDE_AVEC_FICHIER_AJOUTE"), ("manifeste", "MANIFESTE_ALTERE"), ("sans-manifeste", "SAUVEGARDE_INCOMPLETE")])
def test_sauvegardes_refusees(b, tmp_path, cas, code):
    b.mission(0)
    d = tmp_path / "s"
    SB.sauvegarder(b.s, d)
    f = next((d / "natif").rglob("*.json"))
    if cas == "octet": f.write_bytes(f.read_bytes()[:-1] + b" ")
    if cas == "absent": f.unlink()
    if cas == "ajoute": (d / "natif" / "x").write_text("x")
    if cas == "manifeste": (d / "MANIFESTE.json").write_text((d / "MANIFESTE.json").read_text(encoding="utf-8").replace('"compteur": ', '"compteur": 1'), encoding="utf-8")
    if cas == "sans-manifeste": (d / "MANIFESTE.json").unlink()
    _refuse(code, SB.restaurer, d, tmp_path / "r")
    assert not (tmp_path / "r").exists()


def test_sauvegarde_pendant_une_etape_puis_recuperation(b, tmp_path, monkeypatch):
    m, vrai = b.mission(0), S.Service._executer

    def exe(s, *a):
        if not (tmp_path / "pendant").exists():
            SB.sauvegarder(s, tmp_path / "pendant")
        return vrai(s, *a)
    monkeypatch.setattr(S.Service, "_executer", exe)
    b.vider()
    SB.restaurer(tmp_path / "pendant", tmp_path / "r")
    b.s = S.Service(tmp_path / "r", horloge=b.h)
    SB.reconnaitre(b.s, par="operateur:essai", sans_temoin="essai")
    t = O.Travailleur(b.s, "travailleur:apres")
    assert b.vue(m)["situation"] == "INTERROMPUE" and "RECUPEREE" in t.tour()
    b.vider(t)
    assert b.vue(m)["situation"] == "TERMINEE"
