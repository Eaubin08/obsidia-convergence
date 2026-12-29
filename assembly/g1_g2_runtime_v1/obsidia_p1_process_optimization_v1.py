"""P1-FUNCTIONAL-01 : OPTIMISER un processus (workflow) et pas seulement un programme.

Un gain n'est recevable que si toutes les fonctions et toutes les garanties du processus d'origine sont conservées, puis si l'exécution RÉELLE des deux
versions rend les mêmes résultats. Aucun gain économique, énergétique ou environnemental n'est annoncé : il n'est pas mesuré.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import obsidia_p1_native_organs_v1 as N


def _amont(etapes: dict, i: str, vus=()) -> set[str]:
    return {y for x in etapes[i].get("depend_de", []) if x not in vus for y in {x, *_amont(etapes, x, (*vus, i))}}


def _sans_ordre(t: dict) -> dict:
    return {k: t.get(k) for k in ("fonction", "entree", "acteur", "si", "delegation")}


def conservation(avant: dict, apres: dict, garanties: list | None = None) -> dict:
    """Ce qui serait perdu. `garanties` : paires [étape, étape qui doit la précéder] déclarées par l'organisation."""
    a, b = ({t["id"]: t for t in w["etapes"]} for w in (avant, apres))
    pertes = ["FONCTION_SUPPRIMEE:" + i for i in sorted(set(a) - set(b))] + ["ETAPE_AJOUTEE_NON_DEMANDEE:" + i for i in sorted(set(b) - set(a))]
    signal = []
    for i in sorted(set(a) & set(b)):
        x, y = a[i], b[i]
        if _sans_ordre(x) != _sans_ordre(y):
            pertes.append("ETAPE_MODIFIEE:" + i + ":" + ",".join(k for k, v in _sans_ordre(x).items() if v != _sans_ordre(y)[k]))
        if x.get("approbation") and not y.get("approbation"):
            pertes.append("APPROBATION_SUPPRIMEE:" + i)
        if (x.get("ressources") or {}) != (y.get("ressources") or {}):
            pertes.append("BESOIN_EN_RESSOURCE_MODIFIE:" + i)
        if set(b) >= set(a):
            perdus = _amont(a, i) - _amont(b, i)
            pertes += [f"CONTROLE_CONTOURNE:{i} n'attend plus {g}" for g in sorted(perdus) if a[g].get("approbation") or a[g]["fonction"] == "organisation.examiner"]
            signal += [f"ORDRE_RELACHE:{i} n'attend plus {g}" for g in sorted(perdus) if not a[g].get("approbation") and a[g]["fonction"] != "organisation.examiner"]
    for i, g in garanties or []:
        if i in b and g not in _amont(b, i):
            pertes.append(f"GARANTIE_DECLAREE_PERDUE:{i} n'attend plus {g}")
    return {"pertes": sorted(set(pertes)), "a_confirmer": sorted(set(signal))}


def structure(w: dict) -> dict:
    ts = {t["id"]: t for t in w["etapes"]}
    niveau: dict[str, int] = {}

    def n(i):
        if i not in niveau:
            niveau[i] = 1 + max((n(x) for x in ts[i].get("depend_de", [])), default=0)
        return niveau[i]
    return {"etapes": len(ts), "liaisons": sum(len(t.get("depend_de", [])) for t in ts.values()), "profondeur": max(map(n, ts)), "approbations": sum(bool(t.get("approbation")) for t in ts.values())}


def executer(w: dict, ctx: dict) -> dict:
    """Exécute réellement le processus (fonctions sans effet), étapes prêtes en parallèle. Les approbations ne sont pas simulées : un processus qui en contient n'est pas exécuté ici."""
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_workflow_functions_v1 as WF
    if any(t.get("approbation") for t in w["etapes"]):
        return {"etat": "NON_EXECUTE", "motif": "approbation humaine requise"}
    faits, t0 = {}, time.perf_counter()
    ts = {t["id"]: t for t in w["etapes"]}

    def un(t):
        d = time.perf_counter()
        r = WF.executer(t["fonction"], S._resoudre(t.get("entree", {}), faits), {**ctx, **S.contexte_etape(w["etapes"], t, faits)})
        return {"etat": "FAITE" if r["conforme"] else "REFUSEE", "sortie": r["sortie"], "sortie_sha256": S.sha(r["sortie"]), "raisons": r["raisons"], "duree_s": time.perf_counter() - d}
    with ThreadPoolExecutor(3) as ex:
        while len(faits) < len(ts):
            prets = [t for i, t in ts.items() if i not in faits and all(x in faits for x in t.get("depend_de", []))]
            if not prets:
                return {"etat": "BLOQUE", "motif": "cycle"}
            for t, r in zip(prets, ex.map(un, prets)):
                if r["etat"] != "FAITE":
                    return {"etat": "REFUSE", "motif": t["id"] + ":" + str(r["raisons"])[:200]}
                faits[t["id"]] = r
    return {"etat": "EXECUTE", "duree_s": round(time.perf_counter() - t0, 4), "travail_s": round(sum(x["duree_s"] for x in faits.values()), 4), "resultats": {i: N._sha(x["sortie"]) for i, x in faits.items()}}


def comparer(avant: dict, propositions: dict[str, dict], ctx: dict, *, garanties: list | None = None, tours: int = 5) -> dict:
    """Conservation d'abord ; mesure ensuite, alternée, et seulement sur ce qui est recevable. Jamais de classement : les versions non dominées vont à la relecture."""
    import obsidia_product_structural_optimization_v1 as O
    from statistics import median
    ref = executer(avant, ctx)
    lignes, cs = {}, []
    for n, w in propositions.items():
        c, s = conservation(avant, w, garanties), structure(w)
        x = {"conservation": c, "structure": s}
        if not c["pertes"] and ref["etat"] == "EXECUTE":
            da, db = [], []
            for i in range(tours):
                for v, d in (((avant, da), (w, db)) if i % 2 == 0 else ((w, db), (avant, da))):
                    r = executer(v, ctx)
                    d.append(r.get("duree_s"))
                    if r.get("resultats") != ref["resultats"]:
                        c["pertes"].append("RESULTAT_DIFFERENT")
            if None not in da + db:
                x["duree_s"] = {"avant": median(da), "apres": median(db), "etendue_avant": [min(da), max(da)], "etendue_apres": [min(db), max(db)]}
                x["gain_mesure"] = max(db) < min(da)                          # étendues disjointes : sinon on ne conclut pas
        elif not c["pertes"]:
            x["duree_s"], x["gain_mesure"] = None, None
        c["pertes"] = sorted(set(c["pertes"]))
        x["recevable"] = not c["pertes"]
        lignes[n] = x
        cs.append(O.make_candidate(candidate_id="processus-" + n, objective="raccourcir le processus sans rien perdre", baseline={"metrics": structure(avant)}, transformation={"workflow_sha256": N._sha(w)}, resources=[], dependencies=[], constraints=[{"id": "fonctions_et_garanties", "non_negotiable": True, "satisfied": x["recevable"]}],
                                   preserve=sorted(t["id"] for t in avant["etapes"]), expected_effects={"profondeur": s["profondeur"], **({"duree_s": x["duree_s"]["apres"]} if x.get("duree_s") else {})}, adverse_effects=c["a_confirmer"], validation_method="conservation structurelle puis exécution réelle des deux versions", rollback={"workflow": "version précédente conservée"}, provenance={"sources": ["p1:workflow"]}))
    tri = {r["candidate_id"][10:]: r["admissible_for_review"] for r in O.compare_candidates(cs, criteria=[{"id": "profondeur"}, {"id": "duree_s"}])["candidates"]}
    return {"avant": {**structure(avant), "execution": ref["etat"]}, "propositions": lignes, "admissibles": [n for n in propositions if tri[n]], "classement": None, "gains_non_mesures": ["coût", "énergie", "environnement"], "decision": "relecture humaine ; un ordre relâché doit être confirmé"}
