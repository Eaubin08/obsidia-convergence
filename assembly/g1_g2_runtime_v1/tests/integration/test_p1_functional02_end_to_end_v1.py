"""P1-FUNCTIONAL-02 : bout en bout, influence de chaque donnée, surfaces nouvelles, pilote Obsidia en lecture seule, CLI, reçu K1 (essai de substitution)."""
import copy
import json
import sqlite3
import subprocess
import time

import pytest
from test_p1_functional02_scheduler_v1 import DESK, LOT, ROOT, A, B, Banc, O, S, _capacite_desk, _modifier_mission, chaine

import obsidia_p1_internal_pilot_v1 as IP
import obsidia_p1_service_backup_v1 as SB


@pytest.fixture
def b(tmp_path):
    return Banc(tmp_path / "s")


def _decider(b, m, choix="APPROUVER", org=A):
    d = b.vue(m, org)["motif"]["demande_ref"]
    b("lin", "approbation.decider", org=org, demande_ref=d, liaison_sha256=b("lin", "approbation.lire", org=org, demande_ref=d)["liaison_sha256"], choix=choix, motif="vu")


def _attendre(f, s=60):
    t = time.time()
    while not f() and time.time() - t < s:
        time.sleep(0.3)
    assert f()


# ═════════ H01 ═════════
def test_bout_en_bout_missions_concurrentes_processus_reels(tmp_path):
    """Deux organisations, processus de fond réels, attente humaine, dépendance, ressource, révocation, refus, effet réel ; perte du service au milieu ; reprise."""
    b = Banc(tmp_path / "s", (A, B), horloge=False)
    accord = chaine(3)
    accord["etapes"][1]["approbation"] = True
    b.mission(0, accord)
    b.mission(1, apres=[{"mission_ref": LOT(0)}])
    b.mission(2, chaine(2, DESK()))
    b.mission(3, copy.deepcopy(accord))
    b.mission(4, {"etapes": [{"id": "agir", "fonction": "effet.demander", "entree": {"operation": "WORLD_ACTION"}, "approbation": True}]})
    b.mission(5), b("ada", "ordonnanceur.retirer", mission_ref=LOT(5))
    b.mission(0, org=B)
    _capacite_desk(b, 0)
    ws = O.demarrer(b.d, nombre=2, duree_max_s=150, bail_s=5)
    try:
        sit = lambda: {i: b.vue(LOT(i))["situation"] for i in range(6)}  # noqa: E731
        _attendre(lambda: sit() == {0: "ATTENTE_APPROBATION", 1: "ATTENTE_DEPENDANCE", 2: "ATTENTE_RESSOURCE", 3: "ATTENTE_APPROBATION", 4: "ATTENTE_APPROBATION", 5: "RECUE"} and b.vue(LOT(0), B)["situation"] == "TERMINEE")
        SB.sauvegarder(b.s, tmp_path / "sauve")                              # pendant que les travailleurs tournent
    finally:
        [w["processus"].kill() for w in ws], [w["processus"].wait() for w in ws]
    (tmp_path / "s").rename(tmp_path / "perdu")
    SB.restaurer(tmp_path / "sauve", b.d)
    b.s = S.Service(b.d)
    SB.reconnaitre(b.s, par="operateur:essai", sans_temoin="perte simulée")
    _decider(b, LOT(0)), _capacite_desk(b, 2)                                # l'organisation change après l'accord : il ne vaut plus, une nouvelle demande est ouverte
    for i in (3, 4):                                                          # demandes encore en attente : dites périmées, rouvertes par la personne responsable
        assert b.vue(LOT(i))["motif"]["demande_perimee"]
        b.refus("DEMANDE_NON_CORRESPONDANTE", "lin", "approbation.decider", demande_ref=(d := b.vue(LOT(i))["motif"]["demande_ref"]), liaison_sha256=b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], choix="APPROUVER", motif="x")
        b("ada", "mission.reprendre", mission_ref=LOT(i))
    b.t = O.Travailleur(b.s, "travailleur:direct")
    b.vider()
    assert b.vue(LOT(0))["situation"] == "ATTENTE_APPROBATION" and b.vue(LOT(0))["faites"] == 1 and "demande_perimee" not in b.vue(LOT(0))["motif"]
    _decider(b, LOT(0)), _decider(b, LOT(3), "REFUSER"), _decider(b, LOT(4))
    b("ada", "ordonnanceur.confier", mission_ref=LOT(5))
    ws = O.demarrer(b.d, nombre=2, duree_max_s=120, inactif_max_s=6, bail_s=5)
    codes = [w["processus"].wait(120) for w in ws]
    x = sit()
    assert codes == [0, 0] and x[0] == x[1] == x[2] == x[5] == "TERMINEE" and x[3] == "REFUSEE", x
    v = b.vue(LOT(4))
    assert v["faites"] == 0 and "PORTE_KX108:HOLD" in json.dumps(v["motif"])
    for o in (A, B):
        assert b("ada", "preuves.verifier", org=o)["objets_verifies"]
    r = b("ada", "ordonnanceur.recu", mission_ref=LOT(1))
    assert {y["travailleur"] for y in r["etapes"].values()} <= {w["id"] for w in ws} | {"travailleur:direct"}


# ═════════ H02 : changer UNE donnée change l'issue ═════════
@pytest.mark.parametrize("cas", ["mandat", "quota", "disponibilite", "dependance", "besoin", "responsabilite", "preuve", "decision"])
def test_influence(tmp_path, cas):
    def monde(change):
        b = Banc(tmp_path / ("avec" if change else "sans"))
        w = chaine(3, DESK())
        w["etapes"][2]["approbation"] = True
        if change and cas == "besoin":
            w["etapes"][1]["entree"]["valeur"] = {"n": "autre"}
        b.mission(1), b.mission(0, w, apres=[{"mission_ref": LOT(1)}])
        if change and cas == "dependance":
            b("ada", "mission.annuler", mission_ref=LOT(1), raison="abandon")
        b.t.organisations = None
        if change and cas == "quota":
            b.s.fixer_quotas(A, executions_par_heure=3)
        while b.vue(LOT(0))["faites"] < 1 and b.t.tour():
            pass
        if change:
            if cas == "mandat": b("ada", "ordonnanceur.retirer", mission_ref=LOT(0))
            if cas == "disponibilite": _capacite_desk(b, 0)
            if cas == "responsabilite": _modifier_mission(b, lead_actor_ref="actor:noe")
            if cas == "preuve":
                c = sqlite3.connect(b.s.magasin.chemin)
                c.execute("DROP TRIGGER p1c_objets_UPDATE")
                c.execute("UPDATE p1c_objets SET corps=replace(corps,'\"n\":0','\"n\":9') WHERE genre='mission' AND ref=?", (LOT(0),))
                c.commit(), c.close()
        b.vider()
        if change and cas == "preuve":
            b.refus("OBJET_ALTERE", "ada", "mission.lire", mission_ref=LOT(0))
            assert b.t.incidents[-1]["code"] == "OBJET_ALTERE"
            return "ALTEREE", 1, None
        if b.vue(LOT(0))["situation"] == "ATTENTE_APPROBATION":
            _decider(b, LOT(0), "REFUSER" if change and cas == "decision" else "APPROUVER"), b.vider()
        v = b.vue(LOT(0))
        rs = b("ada", "mission.lire", mission_ref=LOT(0))["resultats"]
        return v["situation"], v["faites"], rs.get("e1", {}).get("sortie")
    a, z = monde(False), monde(True)
    assert a[:2] == ("TERMINEE", 3) and a != z and (cas == "besoin" or z[0] != "TERMINEE"), (a, z)


# ═════════ G5 : surfaces nouvelles ═════════
def test_dependance_vers_une_autre_organisation(tmp_path):
    b = Banc(tmp_path, (A, B))
    b("ada", "mission.creer", org=B, mission_ref="mission:lot-3", workflow=chaine())
    b("ada", "mission.creer", mission_ref=LOT(0), workflow=chaine())
    x = b.refus("", "ada", "ordonnanceur.confier", mission_ref=LOT(0), apres=[{"mission_ref": LOT(3)}])
    y = b.refus("", "ada", "ordonnanceur.confier", mission_ref=LOT(0), apres=[{"mission_ref": LOT(4)}])
    assert (x.code, x.http) == (y.code, y.http)                                                    # rien ne révèle que la mission existe ailleurs


@pytest.mark.parametrize("champ", ["bail", "travailleur", "genre", "authentification"])
def test_un_appelant_ne_se_donne_pas_un_bail_ni_une_identite(b, champ):
    b.mission(0)
    with pytest.raises(S.Refus):
        b("ada", "mission.avancer", mission_ref=LOT(0), **{champ: "x"})


def test_deux_travailleurs_de_meme_nom_ne_partagent_pas_un_bail(b):
    b.mission(0)
    e = b.s.espace(A, "x")
    j = e.prendre(LOT(0), "travailleur:essai", 60, {})
    with pytest.raises(S.Refus) as x:
        e.prendre(LOT(0), "travailleur:essai", 60, {})
    assert x.value.code == "MISSION_DEJA_PRISE" and not b.s.espace(B, "x").prolonger(j, 60) and e.prolonger(j, 60)


# ═════════ pilote Obsidia ═════════
def _depot(d):
    g = lambda *a, cwd=d: subprocess.run(["git", "-c", "user.name=essai", "-c", "user.email=essai@invalid", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    d.mkdir()
    g("init", "-q", "-b", "main"), (d / "a.py").write_text("x=1\n"), g("add", "."), g("commit", "-qm", "0")
    for n, t in (("un", "x=2\n"), ("deux", "x=3\n"), ("trois", None)):
        g("worktree", "add", "-q", "-b", n, str(d.parent / n))
        w = d.parent / n
        (w / ("a.py" if t else "b.py")).write_text(t or "y=1\n"), g("add", ".", cwd=w), g("commit", "-qm", n, cwd=w)
    return g


def test_pilote_observe_propose_attend_et_ne_modifie_rien(tmp_path, monkeypatch):
    g = _depot(tmp_path / "depot")
    etat = lambda: (g("for-each-ref"), g("worktree", "list"), g("status", "--porcelain", cwd=tmp_path / "un"), (tmp_path / "un" / "a.py").read_text())  # noqa: E731
    avant = etat()
    o = IP.observer(str(tmp_path / "depot"), sessions=False)
    assert etat() == avant and o["empreinte"][0] == o["empreinte"][1] and len(o["chantiers"]) == 4
    s = S.Service(tmp_path / "s")
    IP.lancer(s, o)
    t = O.Travailleur(s, organisations=[IP.ORG])
    while t.tour():
        pass
    q = s.operateur(IP.ORG, IP.OPERATEUR)
    lire = lambda: s.appeler(q, "mission.lire", {"mission_ref": IP.MISSION})["resultat"]  # noqa: E731
    r = lire()["resultats"]
    assert "presentation" not in r and r["planification"]["sortie"]["a_traiter_ensemble"] == [["deux", "un"]] and r["planification"]["sortie"]["independants"] == ["trois"]
    assert r["qualification"]["sortie"]["verdict"] == "QUALIFIEES_EN_LABORATOIRE" and r["traduction"]["sortie"]["besoins"][0]["fichiers"] == ["a.py"]
    # le chantier « un » est aligné par son auteur : le pilote révise sa mission et le conflit disparaît
    (tmp_path / "un" / "a.py").write_text("x=3\n"), g("commit", "-qam", "aligne", cwd=tmp_path / "un")
    s = S.Service(tmp_path / "s")
    IP.lancer(s, IP.observer(str(tmp_path / "depot"), sessions=False))
    t = O.Travailleur(s)
    while t.tour():
        pass
    r = lire()["resultats"]
    assert r["planification"]["sortie"]["a_traiter_ensemble"] == [] and "MEME_CONTENU_PRODUIT_DEUX_FOIS" in r["diagnostic"]["sortie"]["bilan"]
    fo = s.operateur(IP.ORG, IP.FONDATEUR)
    d = next(x for x in s.appeler(fo, "approbation.lister", {})["resultat"] if x["etat"] == "EN_ATTENTE")
    s.appeler(fo, "approbation.decider", {"demande_ref": d["demande_ref"], "liaison_sha256": d["liaison_sha256"], "choix": "APPROUVER", "motif": "lu"})
    while t.tour():
        pass
    p = lire()["resultats"]["presentation"]["sortie"]
    assert p["applique"] is False and p["execution_authorized"] is False and p["mode"] == "READ_AND_PROPOSE" and etat()[0] != avant[0]


def test_pilote_ne_dispose_d_aucune_commande_git_modifiante():
    from scripts import obsidia_p1_functions_cli_v1 as F
    for c in (("commit", "-m", "x"), ("worktree", "remove", "x"), ("branch", "-D", "x"), ("push",), ("checkout", "x"), ("reset", "--hard")):
        with pytest.raises(PermissionError):
            F._git_ro(".", *c)


def test_lecture_partielle_n_autorise_aucune_conclusion_d_independance(tmp_path, monkeypatch):
    _depot(tmp_path / "depot")
    monkeypatch.setattr(IP, "FICHIERS_MAX", 0)
    o = IP.observer(str(tmp_path / "depot"), sessions=False)
    c = IP.comprendre(o)
    p = IP.planifier(c, IP.diagnostiquer(o, c), o)
    assert p["independants"] == [] and set(p["independance_non_etablie"]) == {"un", "deux", "trois"}


def test_controleur_du_pilote_refuse_un_chiffre_faux(tmp_path):
    _depot(tmp_path / "depot")
    o = IP.observer(str(tmp_path / "depot"), sessions=False)
    c = IP.comprendre(o)
    d = IP.diagnostiquer(o, c)
    next(x for x in d["diagnostics"] if x["code"] == "PERIMETRES_CONCURRENTS")["mesure"]["fichiers_differents"] = 7
    x = IP.comparer(o, d, IP.planifier(c, d, o))
    assert IP.qualifier(o, c, d, x)["verdict"] == "REFUSEES"


# ═════════ CLI et reçu K1 ═════════
def _cli(capsys, base, *a):
    from scripts import obsidia_p1_functions_cli_v1 as F
    n = F.main(["--base", str(base), *map(str, a)])
    return n, capsys.readouterr().out


def test_cli_exploitation(tmp_path, capsys):
    import p1_temoin_portable_v1 as TP
    c = lambda *a: _cli(capsys, tmp_path / "b", *a)  # noqa: E731
    s = Banc(tmp_path / "b" / "service", n=2, horloge=False)
    s.mission(0)
    assert c("ordonnanceur", "demarrer", "--inactif-s", "2")[0] == 0
    _attendre(lambda: s.vue(LOT(0))["situation"] == "TERMINEE")
    assert c("ordonnanceur", "arreter")[0] == 0 and "TERMINEE" in c("ordonnanceur", "etat", "--organisation", A, "--acteur", "actor:ada")[1]
    _attendre(lambda: "ARRETE" in c("ordonnanceur", "etat")[1])
    t = TP.Temoin.initialiser(tmp_path / "t", "temoin:cli")
    ecr = lambda n, v: (tmp_path / n).write_text(json.dumps(v), encoding="utf-8") and tmp_path / n  # noqa: E731
    assert c("temoin", "declarer", ecr("f.json", t.fiche()))[0] == 0 and c("temoin", "reconnaitre", "temoin:cli")[0] == 0 and c("temoin", "demande", "--sortie", tmp_path / "d.json")[0] == 0
    r = ecr("r.json", t.recevoir(json.loads((tmp_path / "d.json").read_text(encoding="utf-8"))))
    assert c("temoin", "enregistrer", r, "--demande", tmp_path / "d.json")[0] == 0 and c("temoin", "fraicheur", "--reponse", r)[0] == 0 and c("temoin", "fraicheur")[0] == 2
    assert c("sauvegarde", "creer", tmp_path / "sv")[0] == 0 and c("sauvegarde", "verifier", tmp_path / "sv")[0] == 0 and c("sauvegarde", "restaurer", tmp_path / "sv")[0] == 2
    n, x = _cli(capsys, tmp_path / "b2", "sauvegarde", "restaurer", tmp_path / "sv")
    assert n == 0 and _cli(capsys, tmp_path / "b2", "sauvegarde", "reconnaitre", "--sans-temoin", "x")[0] == 2 and _cli(capsys, tmp_path / "b2", "sauvegarde", "reconnaitre", "--declaration", r)[0] == 2
    # P1-QUALIFICATION-01 : une déclaration ancienne ne suffit plus, le témoin signe un défi neuf
    assert _cli(capsys, tmp_path / "b2", "temoin", "demande", "--controle", "--sortie", tmp_path / "c.json")[0] == 0
    a = ecr("a.json", t.attester(json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))))
    assert _cli(capsys, tmp_path / "b2", "sauvegarde", "reconnaitre", "--declaration", a)[0] == 0
    assert c("pilote", "etat")[0] == 2 and c("fondateur", "finalite-qualifier")[0] == 2


def test_recu_de_finalite_perime_des_que_le_module_change(tmp_path):
    """L'essai K1 réel appartient au Fondateur : ici un essai de substitution, qui ne touche aucune clé."""
    import obsidia_p1_candidate_trials_v1 as CT

    from scripts import obsidia_p1_exploitation_cli_v1 as X
    from scripts import obsidia_p1_functions_cli_v1 as F
    (tmp_path / "test_k.py").write_text("def test_k():\n    pass\n", encoding="utf-8")
    r = X.qualifier_finalite(F, str(tmp_path / "test_k.py"))
    m = tmp_path / "m.py"
    m.write_bytes((ROOT / CT._essai("interruptions")["module"]).read_bytes())
    assert r["conforme"] and r["finalite"]["reussis"] >= 5 and X.recu_valide(r, m), (r["k1"], r["finalite"])
    assert not X.recu_valide({**r, "conforme": True, "k1": {**r["k1"], "resultat": "ECHEC"}}, m)
    m.write_bytes(m.read_bytes() + b"\n")
    assert not X.recu_valide(r, m)
    (tmp_path / "test_k.py").write_text("import pytest\ndef test_k():\n    pytest.skip('x')\n", encoding="utf-8")
    assert X.qualifier_finalite(F, str(tmp_path / "test_k.py"))["conforme"] is False              # un essai ignoré n'est pas un essai réussi


def test_l_etat_se_recalcule_et_ne_clot_rien_sans_recu(tmp_path, monkeypatch):
    import obsidia_p1_functional02_state_v1 as E
    import obsidia_p1_functional03_state_v1 as E3
    for n, v in E.construire().items():
        if n == "CONTRATS.json":                                               # le code a grandi depuis : rien de promis n'est retiré
            assert E3.inclus(json.loads((E.DOSSIER / n).read_text(encoding="utf-8")), json.loads(json.dumps(v))) == []
        elif n != "ETAT_DES_LOTS.json":
            assert json.loads(json.dumps(v)) == json.loads((E.DOSSIER / n).read_text(encoding="utf-8")), n
    assert all(x["tenue"] for x in E.garanties()["garanties"].values())
    # sans reçu, ou avec un reçu forgé à la main : 169
    for contenu in (None, {"conforme": True}):
        d = tmp_path / str(bool(contenu))
        d.mkdir()
        (d / "ESSAIS.json").write_bytes((E.DOSSIER / "ESSAIS.json").read_bytes())
        contenu and (d / "RECU_K1_FINALITE.json").write_text(json.dumps(contenu), encoding="utf-8")
        monkeypatch.setattr(E, "DOSSIER", d)
        assert (E.lots()["clotures"], len(E.lots()["en_attente_du_fondateur"])) == (169, 3)


def test_la_campagne_de_charge_ne_laisse_rien_derriere_elle(tmp_path, monkeypatch):
    import tempfile

    import obsidia_p1_load_campaign_v1 as LC
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    r = LC.palier(1, 2, 2, 1)
    assert all(r["controles"].values()) and not list(tmp_path.iterdir())
