"""P1-RUNTIME-UNIFICATION-01 : organes d'EXPLOITATION raccordés au service natif — traduction, mandats, preuves, contraintes, compositions, ablations. Données fictives."""
import copy
import inspect
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests" / "integration")):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_business_domains_v1 as MD  # noqa: E402
import obsidia_p1_business_workflow_v1 as BW  # noqa: E402
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_integrated_journeys_v1 as J  # noqa: E402
import obsidia_p1_internal_pilot_v1 as IP  # noqa: E402
import obsidia_p1_need_translation_v1 as T  # noqa: E402
import obsidia_p1_service_lab_v1 as L  # noqa: E402
import obsidia_p1_workflow_functions_v1 as WF  # noqa: E402
import obsidia_udip_composition_v1 as COMP  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402

AT = "2026-12-29T10:00:00Z"
STOCK = "mandat:e02:reservation_stock"


@pytest.fixture(scope="module")
def org():
    return L.organisation("org:commerce-labo", missions_en_plus=1, equipe=("actor:ada", "actor:lin", "actor:noe"), mandats={"actor:ada": ["mandat:e02:crm_lecture"], "actor:lin": [{"mandat": STOCK, "expire": "2027-01-01T00:00:00Z"}]},
                          delegations=[{"delegation_ref": "delegation:stock", "mission_ref": "mission:lot-0", "assignor_ref": "actor:lin", "delegatee_ref": "actor:noe", "parent_mandate_ref": STOCK, "valid_from_utc": "2026-01-01T00:00:00Z", "expires_utc": "2028-01-01T00:00:00Z"}])


def ctx(org, acteur="actor:lin", **x):
    return {"org": org, "at": AT, "mission_ref": "mission:lot-0", "acteur": acteur, "delegation": None, "porte": lambda: {"status": "HOLD"}, "amont": {"stock": {"etat": "FAITE", "sortie_sha256": "a" * 64}}, "graphe": {}, **x}


def reserver(**x):
    d = {"sku": "S1", "quantite": 2, "unite": "boites", "commande_ref": "C1", **x.pop("donnees", {})}
    return {"domaine": "E02", "operation": "RESERVER_RESSOURCE", "donnees": d, "constats": {"registre_stock_labo": "stock"}, "preuves": {"etat_stock_initial": "stock"}, **x}


def operer(org, e, **x):
    return WF.executer("metier.operer", e, ctx(org, **x))


# ═════════ opération métier : identité, mandat, preuves viennent du service ═════════
def test_operation_traduite_avec_le_mandat_natif(org):
    r = operer(org, reserver())
    s = r["sortie"]
    assert r["conforme"] and s["identite"] == "VERIFIED_IN_LOCAL_REGISTRY" and s["mandat"]["affectation"] == "assignment:lin-e02-reservation_stock"
    assert s["preuves"] == {"etat_stock_initial": "a" * 64} and s["preuves_manquantes"] == ["mandat_commercial"] and s["ir_noeuds"] > 10 and s["execution_autorisee"] is False


@pytest.mark.parametrize("x,e,code", [
    ({"acteur": "actor:ada"}, {}, "MANDAT_METIER_ABSENT"), ({"at": "2027-01-02T00:00:00Z"}, {}, "MANDAT_METIER_ABSENT"), ({"acteur": "actor:noe"}, {}, "MANDAT_METIER_ABSENT"),
    ({}, {"constats": {"registre_stock_labo": "absente"}}, "MetierRefuse:CONSTAT_SANS_RESULTAT_AMONT"), ({}, {"preuves": {"etat_stock_initial": "absente"}}, "MetierRefuse:PREUVE_SANS_RESULTAT_AMONT"), ({}, {"constats": {}}, "UDIP_DEPENDENCY_MISSING"),
    ({}, {"donnees": {"quantite": 0}}, "UDIP_CONSTRAINT_UNSATISFIED:quantite_positive"), ({}, {"donnees": {"unite": " "}}, "UDIP_CONSTRAINT_UNSATISFIED:unite_commerciale_explicite"), ({}, {"donnees": {"sku": None}}, "UDIP_INPUT_AMBIGUOUS_OR_MISSING"), ({}, {"donnees": {"approved": True}}, "UDIP_PAYLOAD_GOVERNANCE_BYPASS_REFUSED"),
    ({"amont": {"stock": {"etat": "IGNOREE", "sortie_sha256": None}}}, {}, "MetierRefuse:CONSTAT_SANS_RESULTAT_AMONT|MetierRefuse:PREUVE_SANS_RESULTAT_AMONT"), ({}, {"operation": "PAYER"}, "MetierRefuse:OPERATION_METIER_INCONNUE"), ({}, {"domaine": "E99"}, "MetierRefuse:DOMAINE_INCONNU")])
def test_operations_refusees(org, x, e, code):
    r = operer(org, reserver(**e), **x)
    assert not r["conforme"] and any(r["raisons"][0].startswith(c) for c in code.split("|")), r["raisons"]


def test_une_delegation_native_transmet_le_mandat_et_seulement_celui_la(org):
    r = operer(org, reserver(), acteur="actor:noe", delegation="delegation:stock")
    assert r["conforme"] and r["sortie"]["mandat"]["origine"] == "DELEGATION" and r["sortie"]["mandat"]["porte_par"] == "actor:lin"
    assert MD.mandat(org, AT, "mandat:e02:crm_lecture", "actor:noe", "delegation:stock") is None and MD.mandat(org, AT, STOCK, "actor:mia", "delegation:stock") is None
    assert MD.mandat(org, "2027-01-02T00:00:00Z", STOCK, "actor:noe", "delegation:stock") is None      # le mandat du délégant a expiré avant la délégation


def test_domaine_fourni_par_une_organisation_sans_modifier_le_runtime(org):
    p = {**copy.deepcopy(PACKS.PACK_E05_ADMINISTRATION), "domain_id": "E90_ecole", "domain_name": "école"}
    p["operations"] = {"INSCRIRE": {**p["operations"]["CONTROLER_COMPLETUDE"], "entrees": ["eleve"], "mandat_requis": STOCK, "dependances_requises": [], "preuves_necessaires": ["liste"]}}
    e = {"domaine": "E90_ecole", "operation": "INSCRIRE", "donnees": {"eleve": "E-1"}, "pack": p}
    assert operer(org, e)["sortie"]["operation"] == "E90_ecole:INSCRIRE@1.0.0"
    assert "UDIP_GOVERNANCE_BYPASS_REFUSED:allow" in operer(org, {**e, "pack": {**p, "allow": True}})["raisons"][0]
    assert "UDIP_EXECUTION_MODE_NOT_RELEASED" in operer(org, {**e, "pack": {**p, "operations": {"INSCRIRE": {**p["operations"]["INSCRIRE"], "mode_logiciel": "EXECUTION_AUTORISEE"}}}})["raisons"][0]
    faux = {**copy.deepcopy(PACKS.PACK_E02_COMMERCE), "domain_id": "E02"}                       # un pack du registre ne se remplace pas par un pack au mandat plus faible
    faux["operations"]["RESERVER_RESSOURCE"]["mandat_requis"] = "mandat:e02:crm_lecture"
    assert "DOMAINE_DU_REGISTRE_NON_REMPLACABLE" in operer(org, reserver(pack=faux), acteur="actor:ada")["raisons"][0]


# ═════════ logiciels existants ═════════
def lire(org, f, c, **x):
    return WF.executer("logiciel.lire", {"format": f, "contenu": c, **x}, ctx(org))


@pytest.mark.parametrize("f,c,x,attendu", [
    ("SQL_SELECT", {"tables": {"t": [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]}}, {"requete": "SELECT a FROM t WHERE b = 'y'"}, [{"a": 2}]), ("CSV_BYTES", "sku,qty\na,3\n", {}, None), ("JSON_TEXT", '{"a": [1, {"b": null}]}', {}, None), ("XML_TEXT", "<a><b>1</b></a>", {}, None),
    ("OPENAPI_DOCUMENT", json.dumps({"openapi": "3.0.0", "info": {"title": "t", "version": "1"}, "paths": {"/o": {"get": {"responses": {"200": {"description": "ok"}}}}}}), {}, None)])
def test_lire_ce_qu_un_logiciel_a_exporte(org, f, c, x, attendu):
    r = lire(org, f, c, **x)
    assert r["conforme"] and r["sortie"]["valeur"] and len(r["sortie"]["ir_sha256"]) == 64 and r["sortie"]["source_authentifiee"] is False, r["raisons"]
    assert attendu is None or r["sortie"]["valeur"] == attendu
    if f == "CSV_BYTES":
        assert r["sortie"]["valeur"]["rows"] == [{"sku": "a", "qty": 3}]


@pytest.mark.parametrize("f,c,x", [
    ("SQL_SELECT", {"tables": {"t": [{"a": 1}]}}, {"requete": "DELETE FROM t"}), ("SQL_SELECT", {"tables": {"t": [{"a": 1}]}}, {"requete": "SELECT a FROM t; DROP TABLE t"}), ("SQL_SELECT", {"tables": {"t": [{"a": 1}]}}, {"requete": "SELECT z FROM t"}), ("SQL_SELECT", {"tables": {"t; x": [{"a": 1}]}}, {"requete": "SELECT 1"}),
    ("SQL_SELECT", {"tables": {"t": [{"a": 1}]}}, {"requete": "SELECT load_extension('x')"}), ("COM_TYPELIB", "x", {}), ("JSON_TEXT", "{", {}), ("DOCX_BYTES", {"base64": "AAAA"}, {})])
def test_lectures_refusees(org, f, c, x):
    r = lire(org, f, c, **x)
    assert not r["conforme"] and r["raisons"]


# ═════════ contraintes typées ═════════
def K(i, dom, v, regle, att, **x):
    return {"id": i, "domaine": dom, "valeur": v, "regle": regle, "attendu": att, **x}


def contraindre(org, *cs, **x):
    return WF.executer("metier.contraindre", {"contraintes": list(cs), **x}, ctx(org))


def test_contraintes_evaluees_et_composees(org):
    g = {"grandeur": "arret"}
    r = contraindre(org, K("besoin", "E04", 2, "au_moins", 1.5, unite="h", **g), K("tolere", "E02", 2, "au_plus", 180, unite="min", unite_valeur="h", **g))["sortie"]
    assert r["valide"] and {e["satisfaite"] for e in r["evaluations"]} == {True} and r["evaluations"][1]["valeur"] == 120
    r = contraindre(org, K("besoin", "E04", 2, "au_moins", 1.5, unite="h", **g), K("tolere", "E02", 1, "au_plus", 60, unite="min", unite_valeur="h", **g))["sortie"]
    assert not r["valide"] and r["contradictoire"][0]["reason"] == "INTERVALLE_VIDE" and not r["insatisfaites"]      # chacune tenue, intenables ensemble
    assert contraindre(org, K("t", "E04", 90, "au_plus", 80, unite="celsius"))["sortie"]["ecarts"] == ["E04:t:NON_SATISFAITE"]
    assert contraindre(org, K("t", "E04", 90, "au_plus", 80), bloquant=True)["conforme"] is False
    r = contraindre(org, K("t", "E04", 20, "au_plus", 80, unite="celsius", unite_valeur="kelvin"))["sortie"]
    assert r["evaluations"][0]["satisfaite"] is None and [x["id"] for x in r["non_demontree"]] == ["t"]                # unité non convertible : inconnu, jamais satisfait


def test_unites_convertibles_mais_valeurs_contraires(org):
    """Écart trouvé dans EXP-04 : `compose_constraints` seul classe « compatible » 1 kg et 5 g portés par le même identifiant. Le raccord compare après conversion."""
    brut = COMP.compose_constraints({"A": [{"id": "masse", "value": 1, "unit": "kg", "satisfied": True}], "B": [{"id": "masse", "value": 5, "unit": "g", "satisfied": True}]})
    assert brut["admissible"] and brut["compatible"]
    assert not contraindre(org, K("masse", "A", 1, "egal", 1, unite="kg"), K("masse", "B", 5, "egal", 5, unite="g"))["sortie"]["valide"]
    assert contraindre(org, K("masse", "A", 1, "egal", 1, unite="kg"), K("masse", "B", 1000, "egal", 1000, unite="g"))["sortie"]["redondante"]


@pytest.mark.parametrize("c", [{"id": "x", "domaine": "E02", "satisfaite": True, "regle": "egal"}, {"id": "x", "domaine": "E02", "regle": "inconnue"}, {"id": "", "domaine": "E02", "regle": "egal"}])
def test_contrainte_declaree_satisfaite_ou_illisible(org, c):
    assert contraindre(org, c)["raisons"][0].startswith("MetierRefuse:CONTRAINTE_ILLISIBLE")


# ═════════ composition, avis, proposition ═════════
def compose(org, contraintes=(), altere=False, graphe=None):
    a, b = operer(org, reserver())["sortie"], operer(org, reserver(donnees={"sku": "S2"}))["sortie"]
    am = {k: {"etat": "FAITE", "sortie_sha256": S.sha(v)} for k, v in (("a", a), ("b", b))}
    if altere:
        a = {**a, "donnees": {**a["donnees"], "quantite": 9999}}
    c = contraindre(org, *(contraintes or [K("q", "E02", 2, "au_plus", 5)]))["sortie"]
    return WF.executer("composition.qualifier", {"operations": {"a": a, "b": b}, "contraintes": c}, ctx(org, amont=am, graphe=graphe or {}))


def test_composition_qualifiee_sur_les_resultats_reels(org):
    r = compose(org, graphe={"b": ["m"], "m": ["a"], "a": []})["sortie"]
    assert r["valide"] and r["palier"] == "GRAPHE_QUALIFIE" and r["relations"] == [["a", "b"]] and set(r["inconnues"]) == {"PREUVE_NON_RESOLUE:a:mandat_commercial", "PREUVE_NON_RESOLUE:b:mandat_commercial"} and r["execution_autorisee"] is False
    assert compose(org, altere=True)["raisons"] == ["OPERATION_NON_ISSUE_DE_SON_ETAPE:a"]
    ko = compose(org, [K("q", "E02", 9, "au_plus", 5)])["sortie"]
    assert not ko["valide"] and ko["palier"] == "GRAPHE_STRUCTURELLEMENT_VALIDE"
    assert WF.executer("proposition.presenter", {"objet": "x", "composition": ko}, ctx(org))["raisons"][0] == "COMPOSITION_NON_QUALIFIEE:GRAPHE_STRUCTURELLEMENT_VALIDE"
    p = WF.executer("proposition.presenter", {"objet": "x", "composition": r}, ctx(org))["sortie"]
    assert p["nature"] == "PROPOSITION" and p["porte"] == "HOLD" and p["applique"] is False and p["reserves"] == r["inconnues"]


def test_sigma_eclaire_sans_decider(org):
    r = compose(org)["sortie"]
    a = WF.executer("sigma.aviser", {"composition": r}, ctx(org))
    b = WF.executer("sigma.aviser", {"composition": {**r, "inconnues": []}}, ctx(org))
    assert a["conforme"] and b["conforme"] and a["sortie"]["autorite"] == "CONSULTATIVE"
    assert a["sortie"]["propres_au_dossier"] and not b["sortie"]["propres_au_dossier"]
    for avis in (a["sortie"], b["sortie"], {"avis": "BUILD_BLOCK"}, {"avis": "ALLOW"}):                       # aucun avis ne change la proposition ni la porte
        p = WF.executer("proposition.presenter", {"objet": "x", "composition": r, "avis": avis}, ctx(org))["sortie"]
        assert p["porte"] == "HOLD" and p["execution_autorisee"] is False


# ═════════ traduction : cinq classes conservées, langue du métier ajoutée ═════════
def test_cinq_classes_conservees_et_langue_du_metier(org):
    assert {"ADAPTER_DONNEES", "PLANIFIER", "REPARER", "REUNIFIER", "WORKFLOW"} <= set(T.CLASSES)               # FUNCTIONAL-03 en ajoute quatre, n'en retire aucune
    r = T.traduire(J.commerciale(), org=org)
    assert r["analyse"]["domaines"] == ["E02_commercial_enterprise"] and r["analyse"]["autorise"] is False and ["DOMAINES METIERS", "E02_commercial_enterprise"] in r["trace"]
    e = {t["id"]: t for t in r["workflow"]["etapes"]}
    assert e["reserver"]["fonction"] == "metier.operer" and e["reserver"]["depend_de"] == ["lire-stock"] and e["proposition"]["approbation"] is True and e["constat"]["si"] == {"de": "contraintes", "champ": "valide", "egal": False}
    assert S.Service._workflow(None, org, {"lead_actor_ref": "actor:ada"}, r["workflow"])                       # le service l'accepte tel quel


@pytest.mark.parametrize("changer,code", [
    (lambda e: e["reserver"]["operation"].update(nom="PAYER"), "OPERATION_METIER_INCONNUE"), (lambda e: e["reserver"]["operation"].update(domaine="E77"), "DOMAINE_INCONNU"), (lambda e: e["reserver"]["entree"].pop("quantite"), "ENTREE_METIER_MANQUANTE:reserver:quantite"),
    (lambda e: e["reserver"].pop("constats"), "CONSTAT_METIER_MANQUANT:reserver:registre_stock_labo"), (lambda e: e["reserver"].update(action="metier.operer"), "ACTION_ET_OPERATION"), (lambda e: e["reserver"].update(operation="E02"), "OPERATION_ILLISIBLE"),
    (lambda e: e["reserver"]["preuves"].update(etat_stock_initial="nulle-part"), "DEPENDANCE_INCONNUE"), (lambda e: e["organiser"].update(preuves={"x": "lire-stock"}), "PREUVES_SANS_OPERATION")])
def test_besoins_metier_refuses_avant_toute_mission(changer, code):
    b = J.commerciale()
    changer({t["id"]: t for t in b["contrat"]["etapes"]})
    with pytest.raises(T.BesoinRefuse) as x:
        T.traduire(b)
    assert code in str(x.value), str(x.value)


# ═════════ capacités : ce qui existe d'abord ═════════
def chercher(org, attendu, **x):
    return WF.executer("capacite.rechercher", {"format": x.pop("format", "CSV_BYTES"), "exemple": J.EXPORT, "attendu": attendu, **x}, ctx(org))["sortie"]


def test_une_lacune_est_un_essai_manque(org):
    r = chercher(org, [{"ref": "A1", "montant": 10}, {"ref": "A2", "montant": 1200}])
    assert r["couvert_par"] == "lecteur:CSV_BYTES" and not r["lacune"]
    r = chercher(org, [{"reference": "A1"}])
    assert r["lacune"] and r["reutilisable"] == "lecteur:CSV_BYTES" and r["essais"][0]["resultat"] == "COMPATIBLE_INCOMPLET"
    r = chercher(org, 1, format="MAINFRAME")
    assert r["lacune"] and r["reutilisable"] is None and r["essais"][0]["resultat"] == "ABSENT"


# ═════════ un seul système de référence ═════════
def test_aucun_second_systeme():
    """Les organes ajoutés n'ouvrent ni base durable, ni file, ni boucle d'exécution, ni registre d'identités ; les fonctions passent par le registre du service."""
    for m in (MD, J):
        t = inspect.getsource(m)
        assert not [x for x in ("write_text", "write_bytes", "open(", "Thread", "subprocess", "Magasin(", "class Travailleur", "class Service") if x in t], m.__name__
    assert inspect.getsource(MD).count("sqlite3.connect(") == 1 and 'sqlite3.connect(":memory:")' in inspect.getsource(MD)
    assert set(MD.FONCTIONS) <= set(WF.FONCTIONS) and all(WF.FONCTIONS[k] is v for k, v in MD.FONCTIONS.items())
    t = inspect.getsource(UDIP) + inspect.getsource(PACKS)
    assert "sqlite3" not in t and "Service(" not in t
    assert UDIP.INVARIANTS["UDIP_SOVEREIGN_AUTHORITY"] == "NONE" and UDIP.INVARIANTS["KX108_ONLY"] is True


# ═════════ ablations : chaque organe réunifié change vraiment le résultat ═════════
def test_ablations(org, monkeypatch):
    k = [K("masse", "A", 1, "egal", 1), K("masse", "B", 2, "egal", 2)]
    with monkeypatch.context() as m:                                           # algèbre EXP-04
        vide = {x: [] for x in ("compatible", "redondante", "complementaire", "contradictoire", "insatisfaites", "incomparable", "non_demontree")}
        assert not contraindre(org, *k)["sortie"]["valide"]
        m.setattr(COMP, "compose_constraints", lambda c: copy.deepcopy(vide))
        assert contraindre(org, *k)["sortie"]["valide"]
    with monkeypatch.context() as m:                                           # contrat UDIP
        m.setattr(UDIP, "translate_udip_operation", lambda *a, **x: {"status": "HOLD", "reason": "OTE", "details": {}})
        assert not operer(org, reserver())["conforme"]
    with monkeypatch.context() as m:                                           # registre natif des mandats
        m.setattr(MD, "_affectations", lambda o, at: [])
        assert MD.droits(org, AT, {"fonction": "metier.operer", "entree": reserver(), "acteur": "actor:lin"}) == ["MANDAT_METIER_ABSENT:actor:lin:" + STOCK]
    with monkeypatch.context() as m:                                           # qualification du graphe
        m.setattr(COMP, "build_composed_graph_contract", lambda **x: {"etat_qualification_graphe": "GRAPHE_PROPOSE", "validation_errors": ["OTE"], "domaines_versions": {}, "effets_attendus": []})
        assert not compose(org)["sortie"]["valide"]
    with monkeypatch.context() as m:                                           # adaptateur structurel
        import obsidia_product_structural_router_v1 as SR
        m.setattr(SR, "translate_product_input", lambda **x: {"status": "HOLD", "reason": "OTE"})
        assert not lire(org, "CSV_BYTES", "a,b\n1,2\n")["conforme"] and chercher(org, [{"ref": "A1"}])["reutilisable"] is None


# ═════════ pilote : ce qui est déjà acquis ═════════
def test_avancement_des_propositions():
    ch = {}
    p = lambda i, *s: {"id": i, "sujets": list(s)}  # noqa: E731
    d = lambda e, g=None: {"fichier": e.lower() + str(g), "etat": e, "garde": g}  # noqa: E731
    acq = {"declarations": [{"proposition": "declarer-un-responsable", "citation": "non", "source": "consigne"}], "documents": {"a": {"nombre": 1}}, "disputes": [d("TRANCHE_DANS_REFERENCE", "a"), d("REMPLACE_PAR_L_AUTRE", "a"), d("NON_TRANCHE")], "suspendus": {"a": [{"fichier": "x", "deja_garde": "b"}, {"fichier": "y", "deja_garde": None}]}}
    A = lambda i, *s, q=acq: IP.avancement(p(i, *s), q, ch)  # noqa: E731
    assert A("declarer-un-responsable")["statut"] == "OBSOLETE" and A("declarer-un-responsable", q=None)["statut"] == "NON_ETABLI"
    r = A("relire-ensemble-les-chantiers-qui-se-recouvrent")
    assert (r["statut"], r["fait"], r["restant"], r["successions_lues"], r["sans_succession"]) == ("PARTIELLEMENT_EFFECTUE", 1, 2, {"a": 1}, 1)      # une succession éclaire, elle ne tranche pas
    r = A("mettre-a-l-abri-le-travail-non-commite", "a")
    assert (r["statut"], r["a_traiter"]) == ("PARTIELLEMENT_EFFECTUE", ["a:y"])
    tout = {**acq, "suspendus": {"a": [{"fichier": "x", "deja_garde": "b"}]}}
    assert A("mettre-a-l-abri-le-travail-non-commite", "a", q=tout)["statut"] == "DEJA_EFFECTUE" and A("mettre-a-l-abri-le-travail-non-commite", "a", q={**acq, "suspendus": {}})["statut"] == "NON_ETABLI"
    assert A("relire-les-chantiers-sans-apport", "a", "z")["non_etabli"] == 1 and A("garder-une-reference", "z")["statut"] == "RESTANT"
