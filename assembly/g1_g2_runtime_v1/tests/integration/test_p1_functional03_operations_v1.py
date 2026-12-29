"""P1-FUNCTIONAL-03 : optimisation, construction, connecteurs, traduction et parité CLI/API. Données, personnes et logiciels FICTIFS ; exécutions réelles."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests" / "integration")):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_business_apps_v1 as A  # noqa: E402
import obsidia_p1_domain_optimization_v1 as OP  # noqa: E402
import obsidia_p1_functional03_campaign_v1 as K  # noqa: E402
import obsidia_p1_functional03_data_v1 as F  # noqa: E402
import obsidia_p1_functional03_runs_v1 as R  # noqa: E402
import obsidia_p1_integrated_journeys_v1 as J  # noqa: E402
import obsidia_p1_interoperability_v1 as IO  # noqa: E402
import obsidia_p1_need_translation_v1 as T  # noqa: E402
import obsidia_p1_service_lab_v1 as L  # noqa: E402
import obsidia_p1_workflow_functions_v1 as WF  # noqa: E402

AT = "2026-12-29T10:00:00Z"
MANDATS = ["mandat:connecteur:labo-http", "mandat:connecteur:labo-mcp", "mandat:e02:crm_lecture"]


@pytest.fixture(scope="module")
def org():
    return L.organisation("org:f3-essais", mandats={"actor:ada": MANDATS}, equipe=("actor:ada", "actor:lin", "actor:noe"))


@pytest.fixture(scope="module")
def adresse():
    with R.Serveur() as v:
        yield v.adresse


def ctx(org, **x):
    return {"org": org, "at": AT, "mission_ref": "mission:lot-0", "acteur": "actor:ada", "delegation": None, "porte": lambda: {"status": "HOLD"}, "amont": {}, "graphe": {}, **x}


def petit(**x):
    """Une équipe surchargée, une libre : assez petit pour être vérifié à la main."""
    return {"domaine": "operationnel", "objectif": "répartir", "tables": {"taches": F.T("ref equipe heures", ("T1", "a", 6), ("T2", "a", 5), ("T3", "b", 2))}, "observees": ["taches"],
            "indicateurs": {"charge_max": F.I("SELECT MAX(h) FROM (SELECT SUM(heures) AS h FROM taches GROUP BY equipe)", "min", "h"), "deplacees": F.I("SELECT COUNT(*) FROM taches WHERE ref = 'T2' AND equipe <> 'a'", "min", "tâches")},
            "contraintes": [F.K("tenable", "charge_max", "au_plus", 8)], "proteges": ["taches.heures"], "leviers": F.L("taches", "equipe", "ref", ("T1", "T2"), ("a", "b")), **x}


# ═════════ optimisation ═════════
def test_optimisation_verifiee_a_la_main():
    r = OP.derouler(petit())
    assert r["observation"]["initial"] == {"charge_max": 11, "deplacees": 0} and [i["contrainte"] for i in r["restitution"]["insuffisances"]] == ["tenable"]
    p = r["comparaison"]["propositions"]
    assert {tuple(x["choix"].items()): [x["effets"][i]["apres"] for i in ("charge_max", "deplacees")] for x in p.values()} == {(("equipe-t2", "b"),): [7, 1], (("equipe-t1", "b"),): [8, 0]}      # 6 | 5+2 ; 5 | 6+2
    assert r["propositions"]["combinaisons"] == 4 and r["propositions"]["exploration"] != "PARTIELLE" and r["qualification"]["ecarts"] == []


@pytest.mark.parametrize("x,code", [
    ({"domaine": "astrologique"}, "DOMAINE_NON_COUVERT"),
    ({"leviers": F.L("taches", "heures", "ref", ("T1",), (1, 6))}, "LEVIER_SUR_UNE_DONNEE_PROTEGEE"),
    ({"leviers": F.L("taches", "equipe", "ref", ("T9",), ("a", "b"))}, "LEVIER_SANS_LIGNE"),
    ({"propositions": {"magique": {"absent": 1}}}, "PROPOSITION_HORS_LEVIERS"),
    ({"indicateurs": {"charge_max": F.I("DELETE FROM taches", "min", "h")}}, "REFUSE"),
    ({"inconnu": 1}, "CHAMP_INCONNU")])
def test_optimisations_refusees(x, code):
    with pytest.raises(ValueError, match=code):
        OP.derouler(petit(**x))


def test_les_quatorze_domaines_ont_un_contrat_et_une_mission(org):
    assert set(F.CONTRATS) == set(OP.DOMAINES) and len(OP.DOMAINES) == 14
    for d in OP.DOMAINES:
        r = T.traduire(K.optimisation(d), org=org)
        assert r["conservation"]["conserve"], d
        assert [t["id"] for t in r["workflow"]["etapes"] if t.get("approbation")] == ["restitution"], d


def test_un_chiffre_modifie_en_route_est_vu():
    o = OP.observer(petit())
    k = OP.contraindre(o)
    p = OP.proposer(o, k)
    c = OP.comparer(o, p)
    assert OP.qualifier(o, p, c)["ecarts"] == []
    faux = copy.deepcopy(p)
    n = next(iter(faux["propositions"]))
    x = faux["propositions"][n]
    cle = next(k for k, v in x.items() if isinstance(v, dict) and "charge_max" in v)
    x[cle]["charge_max"] = 1
    assert OP.qualifier(o, faux, OP.comparer(o, faux))["ecarts"]


def test_une_execution_ne_demontre_que_ce_qu_elle_a_execute():
    o = OP.observer(petit())
    c = OP.comparer(o, OP.proposer(o, OP.contraindre(o)))
    amont = {"m": {"etat": "FAITE", "sortie_sha256": "a" * 64}}
    f = lambda a, b, **x: OP.confirmer(o, c, {"essai": {"etape": "m", "avant": a, "apres": b, "unite": "s", **x}}, amont)["nature_des_gains"]  # noqa: E731
    assert f(2, 1) == {"executions": {"essai": "DEMONTRE"}, "propositions": "SIMULE_OU_ESTIME"}
    assert f(1, 2)["executions"]["essai"] == f(2, 1, concluant=False)["executions"]["essai"] == "NON_CONCLUANT"        # plus lent, ou étendues qui se recouvrent
    with pytest.raises(OP.OptimisationRefusee, match="MESURE_SANS_EXECUTION_AMONT"):
        OP.confirmer(o, c, {"essai": {"etape": "absente", "avant": 2, "apres": 1}}, amont)


# ═════════ construction ═════════
@pytest.mark.parametrize("famille", [*F.FAMILLES])
def test_familles_voie_cas_et_usage(famille):
    tous = {n: m for l in F.FAMILLES.values() for n, _, m, _, _ in l}
    for n, voie, m, dis, essais in F.FAMILLES[famille]:
        r = A.choisir(m, [K.disponible(x, tous[x], **({"correspondance": F.VERS_ENTREPOT} if n == "entrepot" else {})) for x in dis])
        assert r["voie"] == voie, (n, r)
        if voie == "CONSTRUIRE":
            src, cs, _ = A.registre(m)
            e = {}
            exec(src, e)                                                       # programme produit ici même, sans import ni accès
            assert all(eval(c["expression"], e) == c["attendu"] for c in [*cs, *essais]), n


def test_les_cas_du_contrat_voient_tout_defaut_simple():
    """Une règle oubliée, un passage ouvert depuis n'importe quel état, un effet perdu : aucun ne passe."""
    for l in F.FAMILLES.values():
        for n, _, m, _, _ in l:
            if not m.get("effets_reels"):
                assert R._vus(A, m, A.registre(m)[1]) == "{0}/{0} défauts vus".format(len(R._defauts(m))), n


def test_voies_impossibles_et_pertes_nommees():
    m = copy.deepcopy(F.CRM)
    m["effets_reels"] = ["envoyer un courriel"]
    assert A.choisir(m, [])["voie"] == "IMPOSSIBLE"
    apres = copy.deepcopy(F.CRM)
    del apres["entites"]["opportunite"]["champs"]["relances"]
    apres["exemples"]["opportunite"].pop("relances")
    with pytest.raises(A.ModeleRefuse, match="PERTE_NON_ACCEPTEE"):
        A.evoluer({"avant": F.CRM, "apres": apres})


# ═════════ connecteurs ═════════
def test_deux_logiciels_reels_consommes_en_chaine(org, adresse):
    un = WF.executer("connecteur.appeler", {"connecteur": "labo-http", "adresse": adresse, "operation": "commandes.lister"}, ctx(org))
    deux = WF.executer("connecteur.appeler", {"connecteur": "labo-mcp", "operation": "commandes.lister", "etat": 2}, ctx(org))
    assert un["conforme"] and deux["conforme"], (un["raisons"], deux["raisons"])
    ev = lambda b: WF.executer("evenements.comparer", {"cle": "ref", "avant": un["sortie"]["valeur"], "apres": b}, ctx(org))["sortie"]  # noqa: E731
    assert ev(deux["sortie"]["valeur"])["changement"] is True and ev(un["sortie"]["valeur"])["changement"] is False


@pytest.mark.parametrize("e,code", [({"operation": "commandes.annuler"}, "OPERATION_QUI_MODIFIE"), ({"operation": "commandes.inventer"}, "OPERATION_NON_DECLAREE"), ({"operation": "commandes.lister", "adresse": "http://exemple.invalid"}, "HORS_BOUCLE_LOCALE")])
def test_connecteur_refuse(org, adresse, e, code):
    r = WF.executer("connecteur.appeler", {"connecteur": "labo-http", "adresse": adresse, **e}, ctx(org))
    assert not r["conforme"] and code in " ".join(r["raisons"])


def test_connecteur_exige_le_mandat_natif(org):
    t = {"fonction": "connecteur.appeler", "acteur": "actor:lin", "entree": {"connecteur": "labo-http", "operation": "x"}}
    assert IO.droits(org, AT, t) and not IO.droits(org, AT, {**t, "acteur": "actor:ada"})


# ═════════ traduction ═════════
def test_traduction_inverse_recompile_le_meme_workflow(org):
    w = T.traduire(J.technique())["workflow"]
    i = T.inverser({"workflow": w})
    w2 = T.traduire({k: i[k] for k in ("classe", "objectif", "contrat")})["workflow"]
    net = lambda x: [{k: t[k] for k in ("id", "fonction", "acteur", "entree", "depend_de")} for t in x["etapes"]]  # noqa: E731
    assert net(w) == net(w2) and i["pertes"]
    m = T.inverser({"source": A.registre(F.CRM)[0]})
    assert m["contrat"]["modele"]["entites"] == F.CRM["entites"] and "exemples" in m["pertes"]


@pytest.mark.parametrize("besoin,code", [
    ({"classe": "APPLICATION", "objectif": "x", "contrat": {"modele": {**F.CRM, "effets_reels": ["payer"]}}}, "HORS_PERIMETRE|IMPOSSIBLE"),
    ({"classe": "PREVOIR_LES_VENTES", "objectif": "x", "contrat": {}}, "CLASSE_NON_COUVERTE")])
def test_besoins_hors_perimetre(besoin, code):
    with pytest.raises(ValueError, match=code):
        T.traduire(besoin)


def test_composition_incompatible_ou_lien_perdu():
    b = K.entreprise("http://127.0.0.1:1")
    assert T.traduire(b)["conservation"]["conserve"]
    x = copy.deepcopy(b)
    x["contrat"]["bornes"][1]["au_moins"] = 500
    with pytest.raises(T.BesoinRefuse):
        T.traduire(x)
    x = copy.deepcopy(b)
    x["contrat"]["liens"][0]["entree"] = "contrat.tables.commandes"            # le renvoi au contrat aurait effacé la valeur liée, sans bruit
    with pytest.raises(T.BesoinRefuse, match="LIEN_DANS_UN_RENVOI"):
        T.traduire(x)


# ═════════ ablations : mêmes données, un organe retiré ═════════
def test_ablations(org, adresse, monkeypatch):
    def fausse(o, p):                                                          # second calcul : un chiffre d'exploration falsifié
        n = next(iter(p["propositions"]))
        p["propositions"][n]["indicateurs"]["charge_max"] = 1
        return OP.qualifier(o, p, OP.comparer(o, p))
    o = OP.observer(petit())
    assert fausse(o, OP.proposer(o, OP.contraindre(o)))["verdict"] == "REFUSEES"
    with monkeypatch.context() as m:                                           # le même faux, sans recalcul indépendant : il passerait
        p = OP.proposer(o, OP.contraindre(o))
        vus = iter([o["initial"], *({**x["indicateurs"], **({"charge_max": 1} if i == 0 else {})} for i, x in enumerate(p["propositions"].values()))])
        m.setattr(OP, "mesurer", lambda *a: (next(vus), {}))
        assert fausse(o, p)["verdict"] == "QUALIFIEES_EN_LABORATOIRE"
    libre = OP.derouler(petit(contraintes=[]))["restitution"]                  # contraintes : sans elles, plus aucune insuffisance
    assert not libre["insuffisances"] and OP.derouler(petit())["restitution"]["insuffisances"]
    vide, plein = A.choisir(F.CRM, []), A.choisir(F.CRM, [K.disponible("crm", F.CRM)])      # registre des outils existants
    assert (vide["voie"], plein["voie"]) == ("CONSTRUIRE", "REUTILISER")
    e = {"connecteur": "labo-http", "adresse": adresse, "operation": "commandes.annuler"}
    with monkeypatch.context() as m:                                           # garde d'effet : c'est elle, et non le serveur, qui refuse
        m.setattr(IO, "_choisir", lambda ops, nom: next(o for o in ops if nom in json.dumps(o)))
        r = WF.executer("connecteur.appeler", e, ctx(org))
        assert "OPERATION_QUI_MODIFIE" not in " ".join(r["raisons"])
    assert "OPERATION_QUI_MODIFIE" in " ".join(WF.executer("connecteur.appeler", e, ctx(org))["raisons"])


# ═════════ même mission par l'API, par la CLI et par le service ═════════
def test_parite_cli_api_sur_des_missions_metier(tmp_path):
    """Trois bases jumelles, mêmes besoins : par l'API, par la commande réelle (un processus par appel), en direct. Mêmes résultats, mêmes empreintes, mêmes refus."""
    r = R.parite(tmp_path)
    assert r["identiques"], r["entrees"]
    v = r["entrees"]["cli"].values()
    assert all(x["etat"] == "TERMINEE" and len(x["sorties_sha256"]) >= 8 and len(x["refus"]) == 3 and None not in x["refus"] for x in v)


def test_contre_epreuves_sur_cas_identiques(tmp_path):
    r = R.epreuves(tmp_path)
    assert [x["organe"] for x in r["ablations"] if not x["influence"]] == [] and len(r["ablations"]) >= 10
    assert [x for x in r["besoins_fautifs"] if not x["identifie"]] == []
    assert all(x["identique_apres_retour"] and x["pertes_nommees"] for x in r["traductions_inverses"].values())


def test_cli_optimiser_et_inverser(tmp_path, capsys):
    from scripts import obsidia_p1_functions_cli_v1 as FC
    c = lambda *a: (FC.main(["--base", str(tmp_path / "b"), "metiers", *map(str, a)]), capsys.readouterr().out)  # noqa: E731
    ecrire = lambda n, v: ((tmp_path / n).write_text(v if isinstance(v, str) else json.dumps(v), encoding="utf-8"), tmp_path / n)[1]  # noqa: E731
    n, t = c("optimiser", ecrire("c.json", petit()))
    assert n == 0 and "tenable" in t and "rien n'est appliqué" in t
    assert c("optimiser", ecrire("d.json", petit(domaine="x")))[0] == 2
    assert c("inverser", ecrire("w.json", T.traduire(J.commerciale())["workflow"]))[0] == 0
    assert c("inverser", ecrire("x.py", "a = 1\n"))[0] == 2


def test_aucun_second_moteur():
    neufs = sorted(ROOT.glob("obsidia_p1_functional03_*.py")) + [ROOT / f"obsidia_p1_{n}_v1.py" for n in ("domain_optimization", "business_apps", "interoperability")]
    t = {f.name: f.read_text(encoding="utf-8") for f in neufs}
    assert not [n for n, x in t.items() if "sqlite3.connect(" in x], t.keys()
    assert not [n for n, x in t.items() if "class Service" in x or "class Travailleur" in x or '"ALLOW"' in x]
