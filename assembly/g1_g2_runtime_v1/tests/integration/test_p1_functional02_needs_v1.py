"""P1-FUNCTIONAL-02 : traducteur de besoins, classes RÉUNIFICATION et WORKFLOW ; missions persistantes menées par l'ordonnanceur. Données fictives."""
import copy
import json

import pytest
from test_p1_functional02_scheduler_v1 import LOT, Banc, S  # noqa: F401

import obsidia_p1_business_workflow_v1 as BW
import obsidia_p1_functional_reunification_v1 as F
import obsidia_p1_need_translation_v1 as T
import obsidia_p1_reunification_corpus_v1 as K

MANDAT = {"mandate_id": "m", "allowed_operations": ["CONSTRUCT"], "allowed_formats": ["PYTHON_SOURCE"], "rights": ["READ", "BUILD_CANDIDATE"], "expires_at": "2099-01-01T00:00:00+00:00"}


@pytest.fixture(scope="module")
def annote():
    return F.derouler(K.annote())


# ═════════ réunification ═════════
def test_corpus_annote_aucun_rapprochement_faux(annote):
    m = K.mesurer(annote, K.VERITE)
    assert m["rapprochements_faux"] == 0 and m["ecarts"] == [] and m["paires_annotees"] == 11
    assert annote["qualification"]["verdict"] == "QUALIFIEE_EN_LABORATOIRE" and annote["qualification"]["cas_joues"] >= 20 and annote["dossier"]["modification_autorisee"] is False


def test_rien_n_est_ecarte_en_silence(annote):
    us = set(annote["inventaire"]["unites"])
    places = {i for p in annote["composition"]["provenance"] for i in p["represente"]}
    ecartees = {i for x in annote["composition"]["ecartees"] for i in annote["proposition"]["groupes"][x["unite"]]["membres"]}
    assert places | ecartees == us and not places & ecartees and all(x["motif"] for x in annote["composition"]["ecartees"])


def test_meme_texte_dependance_differente_n_est_pas_un_doublon():
    r = F.classer(F.inventorier(K.annote()))["relations"]
    x = next(y for y in r if {y["a"], y["b"]} == {"nord@1:montants.py:ttc", "sud@1:calculs.py:ttc"})
    assert x["relation"] == "TEXTE_IDENTIQUE_DEPENDANCE_DIFFERENTE"                             # TAUX vaut 20 ici, 10 là


def test_cas_trop_faible_ne_vaut_pas_equivalence():
    """arrondir(-17) donne -20 dans les deux versions ; elles diffèrent pourtant en -15. L'outil n'affirme que l'observation et demande une décision."""
    c = K.annote()
    c["cas"] = {"arrondir": [{"nom": "faible", "expression": "arrondir(-17)", "attendu": -20}]}
    inv = F.inventorier(c)
    r = F.comparer(inv, F.classer(inv), c["cas"])
    p = F.proposer(inv, r, c)
    x = next(y for y in r["relations"] if {y["a"], y["b"]} == {"nord@1:montants.py:arrondir", "nord@2:montants.py:arrondir"})
    assert x["relation"] == "MEME_COMPORTEMENT_OBSERVE" and "arrondir" in {d["nom"] for d in p["decisions_humaines"]}


def _deux(a, b, **k):
    return {"sources": [{"ref": "a", "version": "1", "fichiers": {"m.py": a}}, {"ref": "b", "version": "1", "fichiers": {"m.py": b}}], "conditions_de_qualification": ["x"], "conditions_d_arret": ["y"], **k}


def test_pieges_de_rapprochement():
    rel = lambda a, b: [x["relation"] for x in F.classer(F.inventorier(_deux(a, b)))["relations"]]  # noqa: E731
    assert rel("def f(a, b):\n    return a - b\n", "def f(b, a):\n    return a - b\n") == ["CONTRADICTION"]                 # paramètres échangés
    assert rel("def f(a, b):\n    return a - b\n", "def f(x, y):\n    return x - y\n") == ["STRUCTURE_IDENTIQUE"]
    assert rel("def f(x):\n    return len(x)\n", "def g(x):\n    return max(x)\n") == []                                     # fonctions libres différentes : aucun rapprochement
    assert rel("def f(x):\n    return autre(x)\n", "def f(y):\n    return autre(y)\n") == ["STRUCTURE_IDENTIQUE"]
    assert rel("def f(x, y=1):\n    return x + y\n", "def f(x, y=2):\n    return x + y\n") == ["SIGNATURE_DIFFERENTE"]
    assert rel("import json\n\n\ndef f(x):\n    return json.loads(x)\n", "import marshal as json\n\n\ndef f(x):\n    return json.loads(x)\n") == ["TEXTE_IDENTIQUE_DEPENDANCE_DIFFERENTE"]


@pytest.mark.parametrize("cas,code", [("une-source", "DEUX_SOURCES"), ("sans-conditions", "CONDITIONS_DE"), ("champ", "CHAMP_INCONNU"), ("double", "SOURCE_EN_DOUBLE"), ("trop-grand", "CORPUS_TROP_GRAND"), ("version", "VERSION_PRECEDENTE_ABSENTE")])
def test_demandes_refusees(cas, code):
    c = _deux("a = 1\n", "a = 1\n")
    {"une-source": lambda: c["sources"].pop(), "sans-conditions": lambda: c.pop("conditions_d_arret"), "champ": lambda: c.update(autoriser=True), "double": lambda: c["sources"].append(copy.deepcopy(c["sources"][0])),
     "trop-grand": lambda: c["sources"][0]["fichiers"].update(g="x" * 400_000), "version": lambda: c["sources"][0].update(remplace="z@9")}[cas]()
    with pytest.raises(T.BesoinRefuse, match=code):
        T.traduire({"classe": "REUNIFIER", "objectif": "réunir", "contrat": c}, mandat=MANDAT)


def test_garanties_perdues_refusees(annote):
    c = K.annote()
    c["proteger"] += ["score"]                                                                   # protégée, mais sa dépendance est absente
    q = F.qualifier(annote["inventaire"], annote["proposition"], annote["composition"], c)
    assert q["verdict"] == "REFUSEE" and q["refus"] == ["FONCTION_PROTEGEE_ABSENTE:score"]
    faux = {**annote["composition"], "source": annote["composition"]["source"].replace("return vente - achat", "return achat - vente")}
    q = F.qualifier(annote["inventaire"], annote["proposition"], faux, K.annote())
    assert q["verdict"] == "REFUSEE" and any(x.startswith("FRAGMENT_ALTERE") for x in q["refus"]) and any(x.startswith("COMPORTEMENT_CHANGE") for x in q["refus"])
    with pytest.raises(F.DemandeRefusee, match="DECISION_HORS_OPTIONS"):
        F.composer(annote["inventaire"], annote["proposition"], {"ttc": "RETENIR:inconnu"})


def test_mission_de_reunification_attend_puis_reprend_sans_refaire_l_inventaire(tmp_path):
    b = Banc(tmp_path)
    r = T.traduire({"classe": "REUNIFIER", "objectif": "réunir deux calculs", "contrat": K.annote()}, mandat=MANDAT)
    m = b.mission(0, r["workflow"])
    b.vider()
    assert b.vue(m)["situation"] == "ATTENTE_APPROBATION"
    b.s = S.Service(b.d, horloge=b.h)
    avant = b("ada", "mission.lire", mission_ref=m)["resultats"]
    d = next(x for x in avant["proposer"]["sortie"]["decisions_humaines"] if x["nom"] == "ttc")
    b("ada", "mission.modifier", mission_ref=m, workflow=F.mission(K.annote(), {"ttc": d["options"][1]}))   # la divergence est tranchée par la personne responsable, l'accord reste à donner
    b.t.s = b.s
    b.vider()
    dem = b.vue(m)["motif"]["demande_ref"]
    b("lin", "approbation.decider", demande_ref=dem, liaison_sha256=b("lin", "approbation.lire", demande_ref=dem)["liaison_sha256"], choix="APPROUVER", motif="laboratoire")
    b.vider()
    f = b("ada", "mission.lire", mission_ref=m)
    assert f["etat"] == "TERMINEE" and {k: f["resultats"][k]["debut"] for k in ("inventorier", "proposer")} == {k: avant[k]["debut"] for k in ("inventorier", "proposer")}
    p = f["resultats"]["presenter"]["sortie"]
    assert p["decisions_prises"] == {"ttc": d["options"][1]} and p["qualification"] == "QUALIFIEE_EN_LABORATOIRE" and "ttc" not in {x["nom"] for x in p["decisions_attendues"]} and p["decisions_attendues"]


def test_corpus_reel_lu_dans_git():
    r = F.derouler(K.reel())
    assert r["inventaire"]["illisibles"] == [] and r["inventaire"]["bilan"]["unites"] > 80 and r["qualification"]["verdict"] == "QUALIFIEE_EN_LABORATOIRE"
    noms = {r["inventaire"]["unites"][x["unite"]]["nom"] for x in r["composition"]["ecartees"]}
    assert not {"encode_float", "decode_text"} & noms                                            # `except … as exc` n'est pas une dépendance absente


# ═════════ workflow métier ═════════
def _w(**x):
    c = BW.demande_organisationnelle()
    c.update(x)
    return c


def _etape(c, i):
    return next(t for t in c["etapes"] if t["id"] == i)


@pytest.mark.parametrize("cas,code", [("role", "ROLE_SANS_ACTEUR"), ("action", "ACTION_NON_COUVERTE"), ("dependance", "DEPENDANCE_INCONNUE"), ("cycle", "DEPENDANCES_CIRCULAIRES"), ("separation", "CONTRAINTE_NON_TENUE"), ("sans-accord", "CONTRAINTE_NON_TENUE"), ("ordre", "CONTRAINTE_NON_TENUE"),
                                      ("inaccessible", "ETAPE_INACCESSIBLE"), ("livrable", "LIVRABLE_OU_REUSSITE"), ("entree", "ENTREE_NON_DECLAREE"), ("incomplet", "CONTRAT_INCOMPLET"), ("etranger", "ACTEUR_INCONNU"), ("autorise", "CHAMP_INCONNU")])
def test_workflows_refuses(cas, code):
    import obsidia_p1_service_lab_v1 as L
    c = _w()
    if cas == "role": _etape(c, "examiner")["role"] = "personne"
    if cas == "action": _etape(c, "examiner")["action"] = "payer.fournisseur"
    if cas == "dependance": _etape(c, "planifier")["depend_de"] = ["absent"]
    if cas == "cycle": _etape(c, "examiner")["depend_de"] = ["publier"]
    if cas == "separation": c["acteurs"]["verificateur"] = "actor:ada"
    if cas == "sans-accord": _etape(c, "publier").pop("approbation")
    if cas == "ordre": c["contraintes"].append({"type": "AVANT", "a": "publier", "b": "examiner"})
    if cas == "inaccessible": c["etapes"].append({"id": "jamais", "role": "responsable", "action": "besoin.traduire", "entree": {"valeur": [{"$de": "publier"}, {"$de": "constater"}]}})
    if cas == "livrable": c["livrables"] = ["rapport"]
    if cas == "entree": c["entrees"] = {}
    if cas == "incomplet": c["reussite"] = []
    if cas == "etranger": c["acteurs"]["responsable"] = "actor:inconnu"
    if cas == "autorise": c["autorise"] = True
    with pytest.raises(T.BesoinRefuse, match=code):
        T.traduire({"classe": "WORKFLOW", "objectif": "x", "contrat": c}, org=L.organisation(), mandat=MANDAT)


def _accorder(b, m):
    d = b.vue(m)["motif"]["demande_ref"]
    b("lin" if b("lin", "approbation.lire", demande_ref=d)["executant"] != "actor:lin" else "mia", "approbation.decider", demande_ref=d, liaison_sha256=b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], choix="APPROUVER", motif="vu")
    b.vider()


def test_valide_n_est_pas_autorise(tmp_path):
    """Contrat valide, mais lin n'est pas affecté à la mission : le service refuse."""
    b = Banc(tmp_path)
    r = T.traduire({"classe": "WORKFLOW", "objectif": "x", "contrat": BW.demande_organisationnelle()}, mandat=MANDAT)
    assert r["analyse"]["valide"] and r["autorise"] is False and r["analyse"]["paralleles"] == 2
    b.refus("DROITS_INSUFFISANTS", "ada", "mission.creer", mission_ref=LOT(0), workflow=r["workflow"])


@pytest.mark.parametrize("plafond,branche", [(40, "publier"), (1, "constater")])
def test_demande_organisationnelle_menee_et_evoluee(tmp_path, plafond, branche):
    b, c = Banc(tmp_path, n=0), BW.demande_organisationnelle()
    _etape(c, "controler")["entree"]["regles"][0]["attendu"] = plafond
    w = BW.composer(c)["workflow"]
    m = "mission:relecture"
    b("ada", "mission.creer", mission_ref=m, workflow=w), b("ada", "ordonnanceur.confier", mission_ref=m)
    b.vider()
    if branche == "publier":
        _accorder(b, m)
    r = b("ada", "mission.lire", mission_ref=m)["resultats"]
    autre = {"publier": "constater", "constater": "publier"}[branche]
    assert b.vue(m)["situation"] == "TERMINEE" and r[branche]["etat"] == "FAITE" and r[autre]["etat"] == "IGNOREE" and BW.bilan(c, r)["reussite"] == (branche == "publier")
    if branche == "publier":                                                                     # le besoin change : seules les étapes touchées sont refaites, l'accord est redemandé
        c2 = copy.deepcopy(c)
        _etape(c2, "controler")["entree"]["regles"][0]["attendu"] = 39
        w2 = BW.composer(c2)["workflow"]
        x = b("ada", "mission.modifier", mission_ref=m, workflow=w2)
        assert x["faites"] == BW.difference(w, w2)["conservees"] == ["examiner", "gouverner", "planifier"]
        b.vider()
        assert b.vue(m)["situation"] == "ATTENTE_APPROBATION"
        _accorder(b, m)
        assert b.vue(m)["situation"] == "TERMINEE" and len(b("ada", "mission.historique", mission_ref=m)) > 8


def test_outil_metier_construit_execute_puis_adapte(tmp_path):
    b, c = Banc(tmp_path), BW.outil_metier()
    m = "mission:relecture"
    b("ada", "mission.creer", mission_ref=m, workflow=BW.composer(c)["workflow"]), b("ada", "ordonnanceur.confier", mission_ref=m)
    b.vider(), _accorder(b, m)
    r = b("ada", "mission.lire", mission_ref=m)["resultats"]
    v = r["executer"]["sortie"]["valeurs"]["lignes"]
    assert BW.bilan(c, r)["reussite"] and v["acceptees"] == [{"reference": "A1", "centimes": 10}] and [x["ligne"] for x in v["rejets"]] == [1, 2]
    b("ada", "mission.modifier", mission_ref=m, workflow=BW.composer(BW.outil_metier(5000))["workflow"])
    b.vider(), _accorder(b, m)
    v2 = b("ada", "mission.lire", mission_ref=m)["resultats"]["executer"]["sortie"]["valeurs"]["lignes"]
    assert len(v2["acceptees"]) == 2 and [x["ligne"] for x in v2["rejets"]] == [2]               # le besoin a changé le comportement de l'outil


def test_cinq_classes_et_refus_des_autres():
    assert {"ADAPTER_DONNEES", "PLANIFIER", "REPARER", "REUNIFIER", "WORKFLOW"} <= set(T.CLASSES)               # FUNCTIONAL-03 en ajoute quatre, n'en retire aucune
    with pytest.raises(T.BesoinRefuse, match="CLASSE_NON_COUVERTE"):
        T.traduire({"classe": "PREVOIR_LES_VENTES", "objectif": "x", "contrat": {}}, mandat=MANDAT)
    assert json.dumps(sorted(T.CLASSES))
