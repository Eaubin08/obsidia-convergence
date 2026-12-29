"""P1-FUNCTIONAL-01 : F0 (interruptions, relations, décisions) et trois finalités approfondies (traducteur, construction, optimisation de processus, missions)."""
import copy
import hashlib
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "scripts"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_control_relations_v1 as R  # noqa: E402
import obsidia_p1_functional01_evolution_v1 as EV  # noqa: E402
import obsidia_p1_functional_missions_v1 as FM  # noqa: E402
import obsidia_p1_need_translation_v1 as T  # noqa: E402
import obsidia_p1_process_optimization_v1 as P  # noqa: E402

CTX = {"org": None, "at": "2026-12-15T10:00:00Z", "maintenant": datetime.now(timezone.utc), "mission_ref": "mission:essai", "base": None, "porte": lambda: {}}


# ═════════ F0 ═════════
def test_finalite_negative_interrompue():
    import obsidia_p1_candidate_trials_v1 as C
    r = C.eprouver("interruptions")
    assert r["candidat_conforme"], r["versions"]["candidat"]["cas"]
    assert len(r["versions"]["candidat"]["cas"]) == 5 and r["regressions_du_candidat"] == []


def test_les_sept_decisions_sont_dans_les_fichiers():
    r = json.loads((EV.DOSSIER / "DECISIONS_FONDATEUR.json").read_text(encoding="utf-8"))
    assert r["signature_cryptographique"] is None and [d["decision"] for d in r["decisions"]] == list(range(1, 8))
    for d in r["decisions"]:
        for f, e in d["fichiers"].items():                                                      # fins de ligne : Git peut les convertir, l'empreinte admise est celle de l'une des deux formes
            b = (ROOT.parents[1] / f).read_bytes()
            assert e["avant"] != e["apres"] and e["apres"] in {hashlib.sha256(x).hexdigest() for x in (b, b.replace(b"\r\n", b"\n"), b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))}, f


def _graphe(n, aretes):
    return {"entree": "b0", "blocs": [f"b{i}" for i in range(n)], "complet": True, "appels": {}, "successions": [{"de": f"b{a}", "vers": f"b{b}", "preuve": f"{a}-{b}"} for a, b in sorted(aretes)]}


def test_proprietes_des_relations_sur_graphes_tires_au_hasard():
    """300 graphes, cycles et routes multiples compris : atteignabilité = fermeture transitive calculée autrement (Warshall)."""
    h, vus = random.Random(108), {"cycle": 0, "routes": 0, "absence": 0, "succession_composee_fausse": 0}
    for _ in range(300):
        n = h.randint(2, 6)
        e = {(h.randrange(n), h.randrange(n)) for _ in range(h.randint(0, 9))}
        g, c = _graphe(n, e), {(a, b) for a, b in e}
        for k in range(n):
            c |= {(a, b) for a in range(n) for b in range(n) if (a, k) in c and (k, b) in c}
        for a in range(n):
            for b in range(n):
                x = R.atteignabilite(g, f"b{a}", f"b{b}")
                assert x["vraie"] == ((a, b) in c) and R.succession(g, f"b{a}", f"b{b}")["vraie"] == ((a, b) in e)
                if x["vraie"]:
                    assert x["temoin"][0] == f"b{a}" and x["temoin"][-1] == f"b{b}" and R.chemin(g, x["temoin"])["vraie"]      # le témoin est un vrai chemin
                    vus["succession_composee_fausse"] += (a, b) not in e
                else:
                    vus["absence"] += 1
        vus["cycle"] += any((a, a) in c for a in range(n))
        vus["routes"] += any(sum((a, k) in e and (k, b) in e for k in range(n)) > 1 for a in range(n) for b in range(n))
        for a in range(1, n):                                                                   # domination : retirer le garde coupe la cible
            for b in range(1, n):
                if (0, b) in c and a != b:
                    sans = {(x, y) for x, y in e if a not in (x, y)}
                    q, f = {0}, [0]
                    while f:
                        x = f.pop()
                        for u, v in sans:
                            if u == x and v not in q:
                                q.add(v)
                                f.append(v)
                    assert R.domine(g, f"b{a}", f"b{b}") == (b not in q)
    assert all(v > 20 for v in vus.values()), vus


def test_direction_boucle_et_cas_limites():
    g = _graphe(3, {(0, 1), (1, 1)})
    assert R.atteignabilite(g, "b0", "b1")["vraie"] and not R.atteignabilite(g, "b1", "b0")["vraie"]
    assert not R.atteignabilite(g, "b0", "b0")["vraie"] and R.atteignabilite(g, "b1", "b1")["vraie"]     # jamais réflexive d'office
    assert not R.chemin(g, ["b0"])["vraie"] and R.domine(g, "b0", "b2") is None


# ═════════ traducteur ═════════
@pytest.mark.parametrize("change,texte", [
    (lambda b: b.update(classe="ECRIRE_UN_ROMAN"), "CLASSE_NON_COUVERTE"), (lambda b: b.pop("contrat"), "BESOIN_INCOMPLET"), (lambda b: b.update(objectif=""), "BESOIN_INCOMPLET"),
    (lambda b: b["contrat"]["champs"][0].update(type="objet"), "CHAMP_NON_PRIS_EN_CHARGE"), (lambda b: b["contrat"]["champs"][0].update(cible="x; import os"), "CHAMP_NON_PRIS_EN_CHARGE"), (lambda b: b["contrat"]["champs"].append(dict(b["contrat"]["champs"][0])), "CONTRAT_DE_CHAMPS_INVALIDE")])
def test_besoins_refuses(change, texte):
    b = copy.deepcopy(FM.ADAPTER)
    change(b)
    with pytest.raises(T.BesoinRefuse, match=texte):
        T.traduire(b, mandat=FM.S.WF._mandat(CTX))


def test_sans_mandat_aucune_construction():
    with pytest.raises(T.BesoinRefuse, match="CAPACITE_REFUSEE"):
        T.traduire(FM.ADAPTER, mandat=None)


@pytest.mark.parametrize("besoin", [FM.ADAPTER, FM.PLANIFIER])
def test_le_contrat_change_le_programme_et_les_cas_le_jugent(besoin):
    """Le programme traduit satisfait ses cas ; une altération du programme est vue par au moins un cas."""
    import obsidia_p1_engineering_projects_v1 as EP
    r = T.traduire(besoin, mandat=FM.S.WF._mandat(CTX))["besoin"]
    bon = T.N._muet(EP.run_sandbox_tests, r["source"], r["cas"])
    assert bon["status"] == "ALL_PASS", bon
    vs = list(T.variantes(r["source"], r["fonctions"][0], 60).values())
    with ThreadPoolExecutor(3) as ex:
        vues = sum(x["status"] != "ALL_PASS" for x in ex.map(lambda s: EP.run_sandbox_tests(s, r["cas"]), vs))
    equivalentes = {"ADAPTER_DONNEES": 0, "PLANIFIER": 2}[besoin["classe"]]                    # `>` ou `>=` pret : pret est déjà dans l'ensemble, le programme est le même
    assert vues == len(vs) - equivalentes and len(vs) >= 10, (vues, len(vs))


def test_reparation_trouvee_ambigue_absente_ou_inutile():
    c = FM.REPARER["contrat"]
    r = T.reparer(c)
    assert r["etat"] == "REPARATION_CANDIDATE" and "n >= 10" in r["source"]
    assert T.reparer({**c, "cas": [x for x in c["cas"] if x["nom"] != "juste-sous"]})["etat"] == "REPARATION_AMBIGUE"
    assert T.reparer({**c, "cas": [*c["cas"], {"nom": "autre", "expression": "palier(500)", "attendu": 77}]})["etat"] == "REPARATION_INTROUVABLE"
    assert T.reparer({**c, "source": r["source"]})["etat"] == "RIEN_A_REPARER"


# ═════════ optimisation d'un processus ═════════
def _perd(change, garanties=None):
    a = {"etapes": [{"id": "voir", "fonction": "organisation.examiner"}, {"id": "accord", "fonction": "besoin.traduire", "depend_de": ["voir"], "approbation": True}, {"id": "faire", "fonction": "besoin.traduire", "depend_de": ["accord"], "ressources": FM.POSTE}]}
    b = copy.deepcopy(a)
    change(b["etapes"])
    return P.conservation(a, b, garanties)


@pytest.mark.parametrize("change,perte", [
    (lambda e: e.pop(0), "FONCTION_SUPPRIMEE:voir"), (lambda e: e[1].pop("approbation"), "APPROBATION_SUPPRIMEE:accord"), (lambda e: e[2].update(depend_de=[]), "CONTROLE_CONTOURNE:faire n'attend plus accord"),
    (lambda e: e[1].update(depend_de=[]), "CONTROLE_CONTOURNE:accord n'attend plus voir"), (lambda e: e[2].update(fonction="outil.executer"), "ETAPE_MODIFIEE:faire"), (lambda e: e[2].pop("ressources"), "BESOIN_EN_RESSOURCE_MODIFIE:faire")])
def test_un_gain_obtenu_en_retirant_une_garantie_est_refuse(change, perte):
    assert any(x.startswith(perte) for x in _perd(change)["pertes"])


def test_processus_mesure_et_garantie_declaree():
    r = P.comparer(FM.processus(), FM.propositions(), CTX, tours=3)
    x = r["propositions"]["en-parallele"]
    assert r["admissibles"] == ["en-parallele"] and r["classement"] is None and x["structure"]["profondeur"] == 3 and r["avant"]["profondeur"] == 4
    assert x["conservation"]["a_confirmer"] == ["ORDRE_RELACHE:analyser-b n'attend plus analyser-a"] and x["duree_s"]["apres"] > 0 and isinstance(x["gain_mesure"], bool)
    r = P.comparer(FM.processus(), FM.propositions(), CTX, tours=1, garanties=[["analyser-b", "analyser-a"]])
    assert r["admissibles"] == []                                                               # l'organisation déclare l'ordre nécessaire : plus rien n'est recevable


# ═════════ missions ═════════
def test_mission_longitudinale():
    r = FM.longitudinale()
    assert r["conforme"], r["controles"]


@pytest.mark.parametrize("alteration", [None, "resultat-inattendu", "refus-humain", "stockage-altere"])
def test_mission_transversale(alteration):
    r = FM.mener(alteration)
    assert r["conforme"], r


def test_le_releve_des_missions_est_complet():
    r = json.loads((EV.DOSSIER / "MISSIONS.json").read_text(encoding="utf-8"))
    assert r["conforme"] and r["effets_reels"] == 0 and {x["alteration"] for x in r["alterations"]} == set(FM.ALTERATIONS) and r["alterations_arretees"] == 9


def test_l_etat_se_recalcule_depuis_les_preuves():
    import obsidia_p1_functional01_state_v1 as F
    for n, v in F.construire().items():
        v, fige = json.loads(json.dumps(v)), json.loads((F.DOSSIER / n).read_text(encoding="utf-8"))
        if n == "CONTRAT_DU_RUNTIME.json":                                       # FUNCTIONAL-02 a AJOUTÉ des opérations : celles d'alors gardent leur droit et leurs champs requis, sans perdre un champ facultatif
            assert set(fige["fonctions_de_workflow"]) <= set(v["fonctions_de_workflow"]) and all((y := v["operations"][k])["droit"] == x["droit"] and y["requis"] == x["requis"] and set(x["facultatif"]) <= set(y["facultatif"]) for k, x in fige["operations"].items())
            v, fige = ({k: x for k, x in y.items() if k not in ("operations", "fonctions_de_workflow")} for y in (v, fige))
            # QUALIFICATION-02 a AJOUTÉ des quotas : ceux d'alors gardent leur valeur ; la preuve figée ne change pas
            assert set(fige["quotas_par_defaut"]) <= set(v["quotas_par_defaut"])
            v["quotas_par_defaut"] = {k: v["quotas_par_defaut"][k] for k in fige["quotas_par_defaut"]}
        assert v == fige, n
    l = F.lots()
    assert (l["clotures"], len(l["en_attente_du_fondateur"]), l["techniquement_termines"]) == (169, 3, True)
