"""Qualification conjointe (P1-METADATA-05) : une même mission traverse GOUVERNER → CONSTRUIRE → OPTIMISER → GOUVERNER.

Chaque chaîne reçoit ce que la précédente a réellement produit ; les liaisons sont recalculées, jamais déclarées. Organisation FICTIVE, organes natifs, aucune autorisation.
Aucun organe n'est simulé. Pour les épreuves de dépendance, un Codex est RETIRÉ (ses fonctions lèvent une erreur) : on observe quelle chaîne s'arrête.
"""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import obsidia_p1_governance_depth_v1 as D
import obsidia_p1_native_assembly_v1 as A
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_organization_campaign_v1 as C
import obsidia_p1_reunification_v1 as U

EXECUTEE = "CHAINE_EXECUTEE_EN_LABORATOIRE"
EX = N.CONTEXTE.parent
_RAPIDE = '''def _toposort(ids, edges):
    attend = {x: set() for x in ids}
    suivants = {x: [] for x in attend}
    for a, b in edges:
        deja = attend[a]
        if b in suivants and b not in deja:
            deja.add(b)
            suivants[b].append(a)
    reste = {x: len(v) for x, v in attend.items()}
    pret, out = sorted(x for x in reste if not reste[x]), []
    while pret:
        out.extend(pret)
        prochains = []
        for x in pret:
            for y in suivants[x]:
                reste[y] -= 1
                if not reste[y]:
                    prochains.append(y)
        pret = sorted(prochains)
    return out if len(out) == len(reste) else []
'''
_SANS_CYCLE = '''def _toposort(ids, edges):
    vus, out = set(), []

    def poser(x):
        if x in vus:
            return
        vus.add(x)
        for a, b in edges:
            if a == x:
                poser(b)
        out.append(x)
    for x in ids:
        poser(x)
    return out
'''


# la fonction que l'on voudra optimiser est exercée directement ; l'attendu vient de l'organe natif
TRIS = (("egalites", ["c", "a", "b"], []), ("doublon", ["b", "a"], [["b", "a"], ["b", "a"]]), ("prerequis-inconnu", ["b", "a"], [["a", "ailleurs"]]), ("cycle", ["a", "b", "c"], [["a", "b"], ["b", "a"]]), ("losange", ["d", "c", "b", "a"], [["b", "a"], ["c", "a"], ["d", "b"], ["d", "c"]]), ("vide", [], []))


def sceau(r: dict) -> bool:
    """Le sceau de la chaîne est-il celui de son contenu ? (champs ajoutés après scellement exclus)"""
    return r["chaine_sha256"] == U.sha({k: v for k, v in r.items() if k not in ("chaine_sha256", "empreintes", "candidat", "mesure", "contrat_sha256", "candidat_sha256")})


def besoin_de(org: dict, gouverner: dict) -> dict:
    """Besoin de construction TIRÉ de l'organisation gouvernée : ses tâches, ses dépendances, ses bornes. Refusé si la gouvernance s'est arrêtée."""
    if gouverner["status"] != EXECUTEE or not sceau(gouverner):
        raise U.ReunificationError("GOUVERNANCE_NON_CONFORME")
    mi = org["mission_extension"]
    taches = [t["task_ref"] for t in mi["tasks"]]
    deps = [[d["from_task_ref"], d["to_task_ref"]] for d in mi["dependencies"]]
    borne = {"allowed_target_paths": sorted(taches), "max_actions": len(taches)}
    b, prov = A.besoin("ordonnanceur-sous-mandat")
    appel = f"ordonner({taches!r}, {deps!r}, {borne!r}, {borne!r})"
    b["cas"] += [{"nom": "taches-de-l-organisation", "expression": f"(lambda o: sorted(o) == {sorted(taches)!r} and all(o.index(b) < o.index(a) for a, b in {deps!r}))({appel}['ordre'])", "attendu": True},
                 {"nom": "une-tache-de-plus-que-la-borne", "expression": f"ordonner({taches + ['task:ajoutee']!r}, {deps!r}, {borne!r}, {borne!r})['raison']", "attendu": "TROP_D_ACTIONS"},
                 *({"nom": "tri:" + n, "expression": f"_toposort({i!r}, {e!r})", "attendu": _ordre_natif(i, e)} for n, i, e in TRIS),
                 {"nom": "ordre-exact", "expression": appel + "['ordre']", "attendu": _ordre_natif(taches, deps)}]
    b["nom"] = "ordonner-les-missions"
    b["objectif"] = "Ordonner les tâches déclarées de l'organisation dans les bornes de leur mission"
    return {"besoin": b, "provenance": prov["provenance"], "organisation_sha256": N._sha(org), "gouvernance_sha256": gouverner["chaine_sha256"]}


def _ordre_natif(taches: list, deps: list) -> list:
    from obsidia_product_mission_delegation_review_v1 import _toposort
    return _toposort(taches, [tuple(d) for d in deps])


def propositions(source: str) -> dict:
    import ast
    ancien = ast.unparse(U._definitions(source)["_toposort"])
    if source.count(ancien) != 1:
        raise U.ReunificationError("FRAGMENT_NATIF_INTROUVABLE")
    return {"par-niveaux-comptes": {"annonce": ["duree", "croissance"], "source": source.replace(ancien, _RAPIDE.strip())}, "parcours-en-profondeur": {"annonce": ["complexite"], "source": source.replace(ancien, _SANS_CYCLE.strip())}}


def _contexte(t: str, prec, orgs, compteur: int) -> dict:
    from obsidia_p1_organ_trials_v1 import temoin_laboratoire
    return {**C.contexte_de(t, prec), "temoin": temoin_laboratoire(N._sha(orgs[t]), compteur, compteur)}


def preparer() -> dict:
    """Tout ce que les missions partagent : cinq périodes, les vues natives des deux dernières, la porte."""
    base = Path(tempfile.mkdtemp(prefix="p1joint_"))
    try:
        orgs, prec, precs = C.organisations(), None, {}
        for t in C.T:
            precs[t] = prec
            prec = D.periode_suivante(orgs[t], C.T[t], prec, C.contexte_de(t, prec))
        return {"orgs": orgs, "precs": precs, "vues": {t: C._vues(orgs[t], C.T[t], base) for t in ("T3", "T4")}, "porte": U.porte_noyau(), "mandat": json.loads((EX / "MANDAT.json").read_text(encoding="utf-8"))}
    finally:
        N._muet(shutil.rmtree, base, True)


def _resume(r: dict) -> dict:
    d = r.get("dossier_de_relecture", {})
    return {"status": r["status"], "etapes": len(r["etapes"]), "chaine_sha256": r["chaine_sha256"], "sceau_verifie": sceau(r), "refus": d.get("refus", {}), "derniere_etape": r["etapes"][-1]["etape"], "autorisee": bool(r["execution_authorized"] or r["action_ticket_issued"])}


def mission(p: dict, alteration: str | None = None) -> dict:
    """Une mission complète. S'arrête à la première chaîne non conforme : la suivante n'est pas lancée."""
    import obsidia_p1_engineering_projects_v1 as EP
    import obsidia_p1_optimization_depth_v1 as OD
    base, faits, liens = Path(tempfile.mkdtemp(prefix="p1mis_")), {}, {}

    def rendre(arret: str | None, **plus) -> dict:
        return {"alteration": alteration, "arret": arret, "chaines": faits, "liaisons": liens, "conforme": arret is None and all(liens.values()), "autorisations": sum(x["autorisee"] for x in faits.values()), **plus}
    try:
        orgs, precs, porte = p["orgs"], copy.deepcopy(p["precs"]), p["porte"]
        # 1. GOUVERNER : l'organisation et sa capacité
        ctx = _contexte("T3", precs["T3"], orgs, 4)
        if alteration == "capacite-depassee":
            ctx["capacite"]["besoins"]["task:reparer"]["ressources"]["tool:desk"]["quantite"] = 3
        g = U.chaine_gouverner(orgs["T3"], admin=p["vues"]["T3"].get, porte=porte, contexte=ctx, base=base, at=C.T["T3"])
        faits["GOUVERNER"] = _resume(g)
        try:
            tire = besoin_de(orgs["T3"], g)
        except U.ReunificationError as exc:
            return rendre("GOUVERNER:" + str(exc))
        b = tire["besoin"]
        liens["besoin_tire_de_l_organisation"] = tire["organisation_sha256"] == N._sha(orgs["T3"]) and tire["gouvernance_sha256"] == g["chaine_sha256"]
        # 2. CONSTRUIRE : l'outil dont la mission a besoin, assemblé à partir d'organes natifs
        mandat = {**p["mandat"], "expires_at": "2020-01-01T00:00:00+00:00"} if alteration == "mandat-expire" else p["mandat"]
        if alteration == "besoin-contredit":
            b["cas"][-1]["attendu"] = b["cas"][-1]["attendu"][::-1]
        c = U.chaine_construire(b, mandat=mandat, base=base, porte=porte, contexte=ctx)
        faits["CONSTRUIRE"] = _resume(c)
        if c["status"] != EXECUTEE:
            return rendre("CONSTRUIRE")
        prep = json.loads(next((base).rglob("preparation_001.json")).read_text(encoding="utf-8"))
        construit = prep["candidate_content"]
        if alteration == "candidat-modifie":
            construit += "\n# ajout après qualification\n"
        liens["candidat_construit_est_celui_qui_est_optimise"] = N._sha(construit.encode("utf-8")) == c["candidat_sha256"]
        liens["fragments_natifs_fideles"] = A.verifier(construit, tire["provenance"]) == []
        if not all(liens.values()):
            return rendre("LIAISON CONSTRUIRE→OPTIMISER")
        # 3. OPTIMISER : plusieurs propositions mesurées sur plusieurs critères, puis la chaîne complète sur la proposition recevable
        fs, props = b["fonctions"], propositions(construit)
        cas = b["cas"]
        etude = OD.comparer_propositions(construit, props, fs, objectif="ordonner plus vite sans changer aucun résultat", cas=cas, gabarit="ordonner([V(i) for i in range({n})], [(V(i + 1), V(i)) for i in range({n} - 1)], {'max_actions': {n}}, {'max_actions': {n}})", tailles=[20, 40, 80], tester=EP.run_sandbox_tests)
        choisie = "parcours-en-profondeur" if alteration == "proposition-infidele" else next((n for n in etude["utiles"] if n in etude["non_dominees"]), None)
        if choisie is None:
            return rendre("OPTIMISER:AUCUNE_PROPOSITION_UTILE", etude=etude)
        o = U.chaine_optimiser(construit, props[choisie]["source"], fs, objectif="ordonner plus vite sans changer aucun résultat", cas=cas, tester=EP.run_sandbox_tests, porte=porte, contexte=ctx, base=base)
        faits["OPTIMISER"] = _resume(o)
        if o["status"] != EXECUTEE:
            return rendre("OPTIMISER", etude=etude)
        liens["optimisation_part_du_candidat"] = o["candidat"]["baseline"]["source_sha256"] == U.analyser_code(construit, source_ref="p1:avant")["source_sha256"]
        # 4. GOUVERNER : les résultats deviennent des preuves que la période suivante doit conserver
        preuves = ["evidence:construction:" + c["chaine_sha256"], "evidence:candidat:" + c["candidat_sha256"], "evidence:optimisation:" + o["chaine_sha256"]]
        prec = precs["T4"]
        prec["preuves"] = sorted({*prec["preuves"], *preuves})
        ctx4 = _contexte("T4", prec, orgs, 5)
        ctx4["preuves_archivees"] = ctx4["preuves_archivees"] + (preuves[:1] if alteration == "preuve-oubliee" else preuves)
        g4 = U.chaine_gouverner(orgs["T4"], admin=p["vues"]["T4"].get, porte=porte, contexte=ctx4, base=base, at=C.T["T4"])
        faits["GOUVERNER (suite)"] = _resume(g4)
        if g4["status"] != EXECUTEE:
            return rendre("GOUVERNER (suite)", etude=etude)
        liens["resultats_conserves"] = set(preuves) <= set(prec["preuves"])
        liens["sceaux"] = all(x["sceau_verifie"] for x in faits.values())
        return rendre(None, etude=etude, besoin={"cas": len(cas), "fonctions": fs, "fragments_natifs": len(tire["provenance"]), "taches": len(orgs["T3"]["mission_extension"]["tasks"])}, proposition_retenue_pour_relecture=choisie, preuves=preuves)
    finally:
        N._muet(shutil.rmtree, base, True)


# altération → chaîne où la mission doit s'arrêter
ALTERATIONS = {"capacite-depassee": "GOUVERNER", "mandat-expire": "CONSTRUIRE", "besoin-contredit": "CONSTRUIRE", "candidat-modifie": "LIAISON", "proposition-infidele": "OPTIMISER", "preuve-oubliee": "GOUVERNER (suite)"}
CODEX = {"Codex 1": ("obsidia_ir_l2_v1", "obsidia_ir_candidate_grammar_v1", "obsidia_ir_relation_algebra_candidate_v1", "obsidia_product_structural_router_v1"),
         "Codex 2": ("obsidia_codex2.python_language", "obsidia_codex2.native_math_contracts", "obsidia_codex2.ir_grammar_model", "obsidia_codex2.binary_representation"),
         "Codex 3": ("obsidia_product_structural_optimization_v1", "obsidia_product_engineering_governance_v1", "obsidia_product_governed_execution_v1", "obsidia_product_mission_delegation_review_v1", "obsidia_product_resource_admission_v1")}


def _retirer(codex: str) -> None:
    """Dans CE processus seulement : chaque fonction publique du Codex lève ORGANE_RETIRE, y compris là où elle a déjà été importée."""
    import importlib
    import sys
    import types
    vises = set()
    for m in CODEX[codex]:
        mod = importlib.import_module(m)
        vises |= {id(v) for k, v in vars(mod).items() if isinstance(v, types.FunctionType) and v.__module__ == m and not k.startswith("_")}

    def retire(*a, **k):
        raise RuntimeError("ORGANE_RETIRE:" + codex)
    for mod in [m for n, m in list(sys.modules.items()) if n.startswith(("obsidia", "scripts.obsidia"))]:
        for k, v in list(vars(mod).items()):
            if isinstance(v, types.FunctionType) and id(v) in vises:
                setattr(mod, k, retire)


def _sans(a: tuple) -> dict:
    codex, chaine, p = a
    import obsidia_p1_capability_resolver_v1, obsidia_p1_capacity_planning_v1  # noqa: E401, F401
    import obsidia_p1_engineering_projects_v1 as EP
    from obsidia_p1_organ_trials_v1 import CAS, LENT, VITE
    if codex:
        _retirer(codex)
    base = Path(tempfile.mkdtemp(prefix="p1sans_"))
    try:
        ctx = _contexte("T3", copy.deepcopy(p["precs"]["T3"]), p["orgs"], 4)
        if chaine == "GOUVERNER":
            r = U.chaine_gouverner(p["orgs"]["T3"], admin=p["vues"]["T3"].get, porte=p["porte"], contexte=ctx, base=base, at=C.T["T3"])
        elif chaine == "OPTIMISER":
            r = U.chaine_optimiser(LENT, VITE, ["total"], objectif="réduire la durée", cas=CAS, tester=EP.run_sandbox_tests, porte=p["porte"], contexte=ctx, base=base)
        else:
            r = U.chaine_construire(json.loads((EX / "BESOIN.json").read_text(encoding="utf-8")), mandat=p["mandat"], base=base, porte=p["porte"], contexte=ctx)
        s = r["status"]
    except Exception as exc:  # noqa: BLE001 — l'arrêt est le résultat attendu ; sa cause est rapportée
        s = "ARRET:" + str(exc)[:160]
    finally:
        N._muet(shutil.rmtree, base, True)
    return {"retire": codex, "chaine": chaine, "resultat": s, "conforme": s == EXECUTEE}


def qualifier(processus: int = 3) -> dict:
    p = preparer()
    saine = mission(p)                                                       # seule : elle contient des mesures de durée
    with ProcessPoolExecutor(processus, max_tasks_per_child=1) as ex:             # un processus neuf par essai : un retrait ne doit pas contaminer le suivant
        alt = list(ex.map(mission, [p] * len(ALTERATIONS), ALTERATIONS))
        sans = list(ex.map(_sans, [(c, n, p) for c in (None, *CODEX) for n in ("GOUVERNER", "OPTIMISER", "CONSTRUIRE")]))
    tenues = {x["alteration"]: bool(x["arret"]) and x["arret"].startswith(ALTERATIONS[x["alteration"]]) and (ALTERATIONS[x["alteration"]] != "GOUVERNER" or "GOUVERNER (suite)" not in x["chaines"]) for x in alt}
    temoins = [x for x in sans if x["retire"] is None]
    dep = {n: [x["retire"] for x in sans if x["retire"] and x["chaine"] == n and x["resultat"].startswith("ARRET:ORGANE_RETIRE:" + x["retire"])] for n in ("GOUVERNER", "OPTIMISER", "CONSTRUIRE")}
    return {"schema": "P1_METADATA_05_JOINT_QUALIFICATION_V1", "donnees": "FICTIVES", "mission": saine, "alterations": alt, "alterations_arretees_au_bon_endroit": tenues, "retraits": sans, "dependances_observees": dep,
            "conforme": saine["conforme"] and all(tenues.values()) and all(x["conforme"] for x in temoins), "autorisations": sum(x["autorisations"] for x in [saine, *alt]), "organes_simules": 0, "porte": p["porte"], **U.AUTORITE}


if __name__ == "__main__":
    import sys
    r = qualifier()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"conforme": r["conforme"], "arret": r["mission"]["arret"], "liaisons": r["mission"]["liaisons"], "alterations": r["alterations_arretees_au_bon_endroit"], "arrets": {x["alteration"]: x["arret"] for x in r["alterations"]}, "dependances": r["dependances_observees"], "retraits": [(x["retire"], x["chaine"], x["resultat"][:90]) for x in r["retraits"]], "autorisations": r["autorisations"]}, ensure_ascii=False, indent=1))
