"""P1-QUALIFICATION-01, Q02 et Q06 : témoin (rejeu, recul, équivoque, révocation, indisponibilité), corruption, migration et reprises concurrentes.
Tout tourne sur CE poste : aucun de ces essais ne démontre l'indépendance d'un témoin."""
import json
import shutil
import sqlite3
import subprocess
import sys
import time

import pytest
from test_p1_functional02_continuity_v1 import LOT, ROOT, SB, TP, A, Monde, O, S, W, _refuse, b, chaine  # noqa: F401

from test_p1_functional02_scheduler_v1 import Coupure  # noqa: E402
import obsidia_p1_service_maintenance_v1 as MT


def _ancien_et_recent(b, tmp_path):
    """Un état sauvé après la première ancre, puis une vie qui continue et une seconde ancre."""
    t = b.temoin()
    b.mission(0)
    b.ancrer(t)
    vieille = t.derniere()
    SB.sauvegarder(b.s, tmp_path / "vieille")
    b.mission(1)
    b.ancrer(t)
    SB.restaurer(tmp_path / "vieille", tmp_path / "r")
    s = S.Service(tmp_path / "r", horloge=b.h)
    return t, vieille, s, W.Registre(s.magasin, b.h)


# ═════════ Q02 ═════════
def test_une_vieille_declaration_rejouee_ne_legitime_pas_une_restauration_ancienne(b, tmp_path):
    t, vieille, s, r = _ancien_et_recent(b, tmp_path)
    _refuse("RESTAURATION_NON_RECONNUE:REJEU_NON_EXCLU", SB.reconnaitre, s, par="operateur:essai", declaration=vieille)
    d = r.defi()
    _refuse("RESTAURATION_NON_RECONNUE:ROLLBACK_SUSPECTE", SB.reconnaitre, s, par="operateur:essai", declaration=t.attester(d))      # le témoin interrogé MAINTENANT dit vrai


def test_un_defi_sauvegarde_puis_restaure_ne_revaut_rien(b, tmp_path):
    """Le défi attendait encore au moment de la sauvegarde : sa réponse, déjà présentée ensuite, ne doit pas resservir sur l'état restauré."""
    t = b.temoin()
    b.ancrer(t)
    x = t.attester(b.r.defi())
    SB.sauvegarder(b.s, tmp_path / "sv")
    assert b.r.fraicheur(x)["rejeu_exclu"] is True
    SB.restaurer(tmp_path / "sv", tmp_path / "r")
    _refuse("RESTAURATION_NON_RECONNUE:REJEU_NON_EXCLU", SB.reconnaitre, S.Service(tmp_path / "r", horloge=b.h), par="operateur:essai", declaration=x)


def test_un_defi_ne_sert_qu_une_fois_n_attend_pas_et_ne_se_transpose_pas(b):
    t = b.temoin()
    b.ancrer(t)
    d = b.r.defi()
    x = t.attester(d)
    f = b.r.fraicheur(x)
    assert (f["verdict"], f["admissible"], f["rejeu_exclu"]) == ("A_JOUR", True, True)
    assert b.r.fraicheur(x)["verdict"] == "REJEU_NON_EXCLU"                                       # deuxième présentation
    y = t.attester(b.r.defi())
    b.h.avancer(days=8)
    assert b.r.fraicheur(y)["verdict"] == "REJEU_NON_EXCLU"                                       # trop tard
    z = t.attester(b.r.defi())
    assert b.r.fraicheur({**z, "defi": b.r.defi()["defi"]})["verdict"] == "INDETERMINE"            # défi échangé : la signature ne le couvre plus
    assert b.r.fraicheur(t.attester({"schema": TP.DEFI, "defi": "0" * 64}))["verdict"] == "REJEU_NON_EXCLU"   # défi que P1 n'a pas émis
    nue = b.r.fraicheur(t.derniere())
    assert nue["admissible"] and nue["rejeu_exclu"] is False                                      # contrôle courant toujours possible, mais il dit ce qu'il ne prouve pas


@pytest.mark.parametrize("defi", [None, {}, {"schema": "autre", "defi": "0" * 64}, {"schema": "P1_C26_FRESHNESS_CHALLENGE_V1", "defi": "x"}, {"schema": "P1_C26_FRESHNESS_CHALLENGE_V1", "defi": "0" * 64, "de_plus": 1}])
def test_le_temoin_ne_signe_pas_n_importe_quoi(b, defi):
    t = b.temoin()
    b.ancrer(t)
    _refuse("DEFI_ILLISIBLE", t.attester, defi)


def test_un_temoin_revenu_en_arriere_est_vu(b, tmp_path):
    """Son propre disque restauré : la suite raccourcie reste bien signée ; ce sont les ancres gardées par P1 qui le trahissent."""
    t = b.temoin()
    b.mission(0), b.ancrer(t)
    shutil.copy2(t.d / "etat.json", tmp_path / "ancien.json")
    b.mission(1), b.ancrer(t)
    shutil.copy2(tmp_path / "ancien.json", t.d / "etat.json")
    f = b.r.fraicheur(t.attester(b.r.defi()))
    assert f["verdict"] == "TEMOIN_EN_RECUL" and not f["admissible"]


def test_deux_demandes_simultanees_ne_font_pas_signer_deux_histoires(b, tmp_path):
    t = b.temoin()
    b.ancrer(t)
    d = t.derniere()
    prec = {k: d[k] for k in ("counter", "state_head_sha256")}
    for tour in range(4):
        n = prec["counter"] + 1
        ps = []
        for i in range(6):
            f = tmp_path / f"d{tour}-{i}.json"
            f.write_text(json.dumps({"schema": TP.DEMANDE, "counter": n, "state_head_sha256": f"{i:x}" * 64, "precedent": prec}), encoding="utf-8")
            ps.append(subprocess.Popen([sys.executable, str(ROOT / "p1_temoin_portable_v1.py"), "recevoir", "--dossier", str(t.d), "--demande", str(f), "--sortie", str(tmp_path / f"r{tour}-{i}.json")], stdout=subprocess.PIPE))
        for p in ps:
            p.communicate()
        signees = {json.loads(f.read_text(encoding="utf-8"))["state_head_sha256"] for f in tmp_path.glob(f"r{tour}-*.json")}
        assert len(signees) == 1, signees                                                         # une seule histoire signée pour ce numéro
        prec = {"counter": n, "state_head_sha256": signees.pop()}
    assert t.derniere()["counter"] == prec["counter"]


def test_ecriture_du_temoin_interrompue(b):
    t = b.temoin()
    b.ancrer(t)
    (t.d / "etat.tmp").write_bytes(b'{"moitie":')                                                  # coupé avant le remplacement : l'ancien état reste entier
    d = t.derniere()
    assert b.r.fraicheur(d)["verdict"] == "A_JOUR"
    (t.d / "etat.json").write_bytes(b'{"moitie":')
    r = subprocess.run([sys.executable, str(ROOT / "p1_temoin_portable_v1.py"), "derniere", "--dossier", str(t.d)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "Traceback" not in r.stderr


def test_temoin_revoque_ou_muet_puis_restauration(b, tmp_path):
    t, _, s, r = _ancien_et_recent(b, tmp_path)
    _refuse("RESTAURATION_NON_RECONNUE:INCONNU", SB.reconnaitre, s, par="operateur:essai", sans_temoin="le témoin ne répond pas")
    r.revoquer("temoin:un")
    x = SB.reconnaitre(s, par="operateur:essai", sans_temoin="témoin révoqué")
    assert x["legitimite"] == "DECLAREE_NON_DEMONTREE" and x["temoins_ecartes"] == ["temoin:un"]    # possible, sous la responsabilité d'une personne, et écrit


def test_un_retrait_d_autorite_survit_a_une_restauration_ancienne(b, tmp_path):
    SB.sauvegarder(b.s, tmp_path / "avant")
    b.s.inscrire(A, "principal:alpha:noe", "actor:noe", [], actif=False)
    SB.restaurer(tmp_path / "avant", tmp_path / "r")
    s = S.Service(tmp_path / "r", horloge=b.h)
    assert MT.reporter_autorite(b.s.magasin, s.magasin, b.h)["etat"] == "REPORTE"
    SB.reconnaitre(s, par="operateur:essai", sans_temoin="essai")
    with pytest.raises(S.Refus, match="ACCES_REFUSE"):
        s.operateur(A, "actor:noe")
    SB.restaurer(tmp_path / "avant", tmp_path / "r2")
    s = S.Service(tmp_path / "r2", horloge=b.h)
    with pytest.raises(S.Refus, match="ETAT_RESTAURE_NON_RECONNU"):
        s.appeler(s.operateur(A, "actor:noe"), "mission.creer", {"mission_ref": LOT(0), "workflow": chaine()})
    r = MT.reporter_autorite(b.s.magasin, s.magasin, b.h)                                          # la tentative refusée est déjà au journal : les deux histoires ont divergé, le report ne se devine pas
    assert r["etat"] == "NON_ETABLI" and "à refaire par une personne" in r["consequence"]


# ═════════ Q06 ═════════
@pytest.mark.parametrize("cas", ["objet", "journal", "page", "tronquee"])
def test_corruption_jamais_silencieuse(b, cas):
    b.mission(0), b.vider()
    f = b.s.magasin.chemin
    if cas in ("objet", "journal"):
        with sqlite3.connect(f) as c:
            c.execute(f"DROP TRIGGER p1c_{'objets' if cas == 'objet' else 'journal'}_UPDATE")
            c.execute("UPDATE p1c_objets SET corps=REPLACE(corps,'FAITE','FAUTE') WHERE genre='mission'" if cas == "objet" else "UPDATE p1c_journal SET corps=REPLACE(corps,'actor','octar')")
        c.close()
    else:
        brut = bytearray(f.read_bytes())
        if cas == "page":
            brut[len(brut) // 2:len(brut) // 2 + 4096] = b"\xff" * 4096
        f.write_bytes(brut if cas == "page" else brut[:len(brut) // 2])
    with pytest.raises((S.Refus, sqlite3.DatabaseError)):
        s = S.Service(b.d, horloge=b.h)
        for op, k in (("preuves.verifier", {}), ("mission.lire", {"mission_ref": LOT(0)}), ("preuves.journal", {})):
            s.appeler(s.operateur(A, "actor:ada"), op, k)


def test_ecriture_refusee_par_le_disque_ne_laisse_pas_un_etat_partiel(b, monkeypatch):
    """Disque plein simulé au milieu d'une transaction : la version précédente reste la seule, et la suite fonctionne."""
    b.mission(0)
    e = b.s.espace(A, "essai")
    avant = e.lire("mission", LOT(0))
    vrai = S.Magasin._ouvrir

    def plein(m):
        c = vrai(m)
        c.execute(f"PRAGMA max_page_count={c.execute('PRAGMA page_count').fetchone()[0]}")
        return c
    monkeypatch.setattr(S.Magasin, "_ouvrir", plein)
    with pytest.raises(sqlite3.OperationalError):
        e.ecrire("mission", LOT(0), {**avant["corps"], "note": "x" * 300_000}, attendu=avant["version"])
    monkeypatch.undo()
    assert e.lire("mission", LOT(0))["sha"] == avant["sha"]
    b.vider()
    assert b.vue(LOT(0))["situation"] == "TERMINEE"


def test_reprises_concurrentes_apres_un_arret_brutal(b, monkeypatch):
    """Quatre travailleurs découvrent ensemble la même mission interrompue : une seule récupération, un seul résultat retenu par étape."""
    import threading
    b.mission(0, chaine(4))
    vrai = S.WF.executer

    def coupe(*a, **k):
        raise Coupure
    monkeypatch.setattr(S.WF, "executer", coupe)
    with pytest.raises(Coupure):
        b.t.tour()
    monkeypatch.setattr(S.WF, "executer", vrai)
    b.h.avancer(minutes=20)
    ws = [O.Travailleur(b.s, f"travailleur:{i}") for i in range(4)]

    def vider(w):
        fin = time.monotonic() + 40
        while time.monotonic() < fin and b.vue(LOT(0))["situation"] not in ("TERMINEE", "QUARANTAINE"):
            w.tour()
    fils = [threading.Thread(target=vider, args=(w,)) for w in ws]
    [f.start() for f in fils], [f.join() for f in fils]
    v = b.vue(LOT(0))
    assert (v["situation"], v["interruptions"], v["faites"]) == ("TERMINEE", 1, 4)
    versions = b.s.espace(A, "essai").versions("mission", LOT(0))
    for i in range(4):
        assert len({x["corps"]["resultats"][f"e{i}"]["debut"] for x in versions if f"e{i}" in x["corps"]["resultats"]}) == 1
