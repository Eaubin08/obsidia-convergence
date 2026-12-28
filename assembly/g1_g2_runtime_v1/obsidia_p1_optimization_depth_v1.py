"""OPTIMISER en profondeur (P1-METADATA-04) : plusieurs propositions comparées sur des critères mesurés, croissance algorithmique, organisation des tâches.

NON SOUVERAIN. Les organes sont ceux de la chaîne (préservation, bac à sable confiné, BUILD08, BUILD04). Aucun classement universel n'est produit : les propositions
non dominées sont présentées, la décision reste humaine. Un gain annoncé n'est jamais compté comme un gain observé.
"""
from __future__ import annotations

import ast
import json
import math
from statistics import median

import obsidia_p1_chain_organs_v1 as B
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

CRITERES = ("duree", "memoire", "instructions_executees", "complexite", "croissance")
_BANC = '''
import sys as _s, time as _t, tracemalloc as _m
_SOURCES = %r
_CAS = %r
_GABARIT = %r
_TAILLES = %r
class V(int):
    # valeur dont chaque comparaison ou hachage est du Python : les parcours cachés dans le C (« x in liste ») deviennent comptables
    def __eq__(self, o): return int(self) == int(o)
    def __lt__(self, o): return int(self) < int(o)
    def __hash__(self): return hash(int(self))
def _espace(src):
    d = {"__name__": "candidat", "V": V}
    exec(compile(src, "candidat", "exec"), d)
    return d
def _compter(d, x):
    n = [0]
    def suivre(f, quoi, arg):
        f.f_trace_opcodes = True
        if quoi == "opcode": n[0] += 1
        return suivre
    for _ in range(2):
        n[0] = 0
        _s.settrace(suivre)
        try: eval(x, d)
        finally: _s.settrace(None)
    return n[0]
def p1_comparer(tours=15, cible_ns=3000000):
    e = [_espace(s) for s in _SOURCES]
    c = [compile(x, "cas", "eval") for x in _CAS]
    ref = None
    out = []
    for d in e:
        try: r = [repr(eval(x, d)) for x in c]
        except Exception as exc: r = ["ERREUR:" + type(exc).__name__]
        ref = r if ref is None else ref
        out.append({"identiques": r == ref, "instructions_executees": 0, "durees_ns": [], "memoire": 0, "croissance": []})
    bons = [k for k, o in enumerate(out) if o["identiques"]]
    n = 1
    while True:
        a = _t.perf_counter_ns()
        for _ in range(n):
            for x in c: eval(x, e[0])
        if _t.perf_counter_ns() - a >= cible_ns or n >= 1 << 18: break
        n *= 2
    for i in range(tours):
        for k in (bons if i %% 2 == 0 else bons[::-1]):
            a = _t.perf_counter_ns()
            for _ in range(n):
                for x in c: eval(x, e[k])
            out[k]["durees_ns"].append((_t.perf_counter_ns() - a) / n)
    for k in bons:
        for x in c: eval(x, e[k])
        _m.start()
        for x in c: eval(x, e[k])
        out[k]["memoire"] = _m.get_traced_memory()[1]; _m.stop()
        out[k]["instructions_executees"] = sum(_compter(e[k], x) for x in c)
        for t in _TAILLES:
            x = compile(_GABARIT.replace("{n}", str(t)), "taille", "eval")
            out[k]["croissance"].append([t, _compter(e[k], x)])
    return out
'''


def _pente(points: list) -> float | None:
    """Travail compté, comparaisons et hachages compris (valeurs V du gabarit). Exposant observé entre les deux plus grandes tailles (1 : linéaire ; 2 : quadratique). Observation bornée, pas une preuve de complexité."""
    if len(points) < 2 or min(p[1] for p in points[-2:]) <= 0:
        return None
    (a, x), (b, y) = points[-2:]
    return round(math.log(y / x) / math.log(b / a), 2)


def comparer_propositions(avant: str, propositions: dict, fonctions: list[str], *, objectif: str, cas: list, gabarit: str, tailles: list[int], tester) -> dict:
    """`propositions` : {nom: {source, annonce: [critères annoncés comme améliorés]}}."""
    import obsidia_p1_lots_depth_v1 as D
    import obsidia_product_structural_optimization_v1 as O
    noms = list(propositions)
    valeurs = [c["expression"] for c in cas if "attendu" in c]
    r = tester(_BANC % ([avant, *(propositions[n]["source"] for n in noms)], valeurs, gabarit, list(tailles)), [{"nom": "banc", "expression": "p1_comparer()", "attendu": None}])
    detail = (r.get("results") or [{}])[0].get("detail", "")
    if " OBTENU " not in detail:
        raise U.ReunificationError("BANC_SANS_RESULTAT:" + str(r.get("status")) + ":" + (detail or str(r.get("lanceur") or r.get("stderr") or ""))[:200])
    mesures = json.loads(detail.split(" OBTENU ", 1)[1])
    lire = lambda m, src: {"duree": round(median(m["durees_ns"])) if m["durees_ns"] else None, "memoire": m["memoire"] or None, "instructions_executees": m["instructions_executees"] or None, "complexite": B.complexite(src), "croissance": _pente(m["croissance"])}  # noqa: E731
    base, lignes, candidats = lire(mesures[0], avant), {}, []
    memo: dict[str, dict] = {}

    def essayer(source: str, c: list) -> dict:                               # l'origine n'est essayée qu'une fois ; mêmes cas, même confinement
        k = N._sha([source, c])
        if k not in memo:
            memo[k] = tester(source, c)
        return memo[k]
    for n, m in zip(noms, mesures[1:]):
        src, annonce = propositions[n]["source"], propositions[n].get("annonce", [])
        x = lire(m, src)
        p = U.comparer_fonctions(avant, src, fonctions, cas=cas, tester=essayer)
        codes = D.comparer(avant.encode(), src.encode())["codes_retires"]
        gagnes = sum(b < a for a, b in zip(mesures[0]["durees_ns"], m["durees_ns"])) / max(1, len(m["durees_ns"]))
        verdicts = {k: "NON_MESURE" if base[k] is None or x[k] is None else B._verdict(base[k], x[k], {"duree": .03, "memoire": .05, "croissance": .15}.get(k, 1e-9), gagnes if k == "duree" else None) for k in CRITERES}
        refus = (["FONCTION_NON_PRESERVEE:" + ",".join(p["non_preservees"])] if p["non_preservees"] else []) + (["RESULTATS_DIFFERENTS"] if not m["identiques"] else []) + ["GARANTIE_RETIREE:" + c for c in codes]
        annonces = {k: {"AMELIORATION_MESUREE": "OBSERVE", "REGRESSION_MESUREE": "CONTREDIT"}.get(verdicts[k], "SUPPOSE_NON_DEMONTRE") for k in annonce}
        c = O.make_candidate(candidate_id="opt-" + n, objective=objectif, baseline={"metrics": base}, transformation={"cible_sha256": N._sha(src)}, resources=[], dependencies=[], constraints=[{"id": "preservation_et_garanties", "non_negotiable": True, "satisfied": not refus}], preserve=fonctions,
                             expected_effects={k: v for k, v in x.items() if v is not None}, adverse_effects=[k for k, v in verdicts.items() if v == "REGRESSION_MESUREE"], validation_method="cas bornés confinés, mesures répétées", rollback={"source_sha256": N._sha(avant)}, provenance={"sources": ["p1:avant", "p1:" + n]})
        candidats.append(c)
        lignes[n] = {"mesures": x, "verdicts": verdicts, "preservation": {k: v["verdict"] for k, v in p["fonctions"].items()}, "refus": refus, "gains_annonces": annonces, "croissance_points": m["croissance"], "candidat_sha256": c["candidate_sha256"]}
    tri = {c["candidate_id"][4:]: c for c in O.compare_candidates(candidats, criteria=[{"id": k, "origin": "mesure confinée"} for k in CRITERES])["candidates"]}
    admis = [n for n in noms if tri[n]["admissible_for_review"]]
    mieux = lambda a, b: all((lignes[a]["mesures"][k] or 0) <= (lignes[b]["mesures"][k] or 0) for k in CRITERES) and any((lignes[a]["mesures"][k] or 0) < (lignes[b]["mesures"][k] or 0) for k in CRITERES)  # noqa: E731
    for n in noms:
        lignes[n]["dominee_par"] = [a for a in admis if a != n and mieux(a, n)] if n in admis else []
    corps = {"schema": "P1_METADATA_04_PROPOSALS_V1", "objectif": objectif, "origine": base, "croissance_origine": mesures[0]["croissance"], "propositions": lignes, "admissibles": admis, "refusees": [n for n in noms if n not in admis],
             "non_dominees": [n for n in admis if not lignes[n]["dominee_par"]], "utiles": [n for n in admis if any(v == "AMELIORATION_MESUREE" for v in lignes[n]["verdicts"].values())], "classement": None, "classement_motif": "aucune pondération universelle : le choix entre critères appartient au relecteur",
             "limite": "mesures de ce poste, sur ces cas ; l'exposant est observé entre deux tailles", **U.AUTORITE}
    return {**corps, "comparaison_sha256": N._sha(corps)}


# ───────────── organisation des tâches et dépendances ─────────────
def _fermeture(taches: list[str], liens: list[tuple[str, str]]) -> set[tuple[str, str]]:
    suite = {t: {b for a, b in liens if a == t} for t in taches}
    out = set()
    for t in taches:
        pile = list(suite[t])
        while pile:
            x = pile.pop()
            if (t, x) not in out:
                out.add((t, x))
                pile += suite[x]
    return out


def organiser(org: dict, besoins: dict, at: str, *, proposition: list[tuple[str, str]] | None = None) -> dict:
    """Organisation actuelle (séquentielle) contre organisation proposée. `proposition` : dépendances (tâche, prérequis) ; par défaut, les dépendances redondantes sont retirées."""
    import copy

    import obsidia_p1_capacity_planning_v1 as K
    import obsidia_product_structural_optimization_v1 as O
    m = org["mission_extension"]
    taches = [t["task_ref"] for t in m["tasks"]]
    liens = sorted({(d["from_task_ref"], d["to_task_ref"]) for d in m["dependencies"]})
    ordre = _fermeture(taches, liens)
    redondants = [x for x in liens if x in _fermeture(taches, [y for y in liens if y != x])]
    if proposition is None:
        garde = list(liens)
        for x in liens:                                                       # réduction : chaque retrait est vérifié sur l'ordre complet
            essai = [y for y in garde if y != x]
            if _fermeture(taches, essai) == ordre:
                garde = essai
        proposition = garde
    nouveau = _fermeture(taches, proposition)
    perdus, cycle = sorted(ordre - nouveau), sorted({a for a, b in nouveau if a == b})
    q = copy.deepcopy(org)
    q["mission_extension"]["dependencies"] = [{"dependency_ref": f"proposee:{i}", "mission_ref": next(t["mission_ref"] for t in m["tasks"] if t["task_ref"] == a), "from_task_ref": a, "to_task_ref": b, "kind": "SEQUENTIAL"} for i, (a, b) in enumerate(proposition)]
    plan = K.planifier(q, besoins, at) if not cycle else {"etat": "REFUSEE", "refus": ["DEPENDANCE_CIRCULAIRE"], "duree_totale_h": None, "occupation": {}, "suppositions": []}
    sequentiel = sum(b["duree_h"] for t, b in besoins.items() if t in taches)
    modele = {"scope": m["organization_id"], "entities": [{"id": t, "kind": "task", "source_refs": ["p1:organisation"]} for t in taches], "relations": [{"source": a, "target": b, "kind": "DEPENDS_ON", "source_ref": "p1:proposition"} for a, b in proposition], "facts": []}
    refus = [f"ORDRE_PERDU:{a}→{b}" for a, b in perdus] + ["CYCLE:" + x for x in cycle] + plan["refus"]
    hyp = bool(plan["suppositions"])
    return {"schema": "P1_METADATA_04_TASK_ORGANISATION_V1", "dependances": {"avant": len(liens), "apres": len(proposition), "redondantes": [list(x) for x in redondants]}, "structure": [f["kind"] for f in O.analyze_structure(modele)["findings"]], "refus": refus,
            "duree_h": {"sequentielle": sequentiel, "proposee": plan["duree_totale_h"], "nature": "CALCULEE_SOUS_HYPOTHESES" if hyp else "CALCULEE_SUR_DUREES_MESUREES", "suppositions": plan["suppositions"]}, "occupation": plan["occupation"], "plan_sha256": plan.get("plan_sha256"),
            "etat": "ADMISSIBLE_A_LA_RELECTURE" if not refus else "REFUSEE", "allocation_effectuee": False, **U.AUTORITE}


# ───────────── cas d'étude rejouable ─────────────
AVANT = '''def doublons(valeurs):
    if not isinstance(valeurs, list):
        raise TypeError("LISTE_REQUISE")
    vus = []
    doubles = []
    for v in valeurs:
        if v in vus and v not in doubles:
            doubles.append(v)
        vus.append(v)
    return doubles
'''
PROPOSITIONS = {
    "ensemble": {"annonce": ["duree", "croissance"], "source": '''def doublons(valeurs):
    if not isinstance(valeurs, list):
        raise TypeError("LISTE_REQUISE")
    vus = set()
    doubles = {}
    for v in valeurs:
        if v in vus:
            doubles[v] = None
        vus.add(v)
    return list(doubles)
'''},
    "compteur": {"annonce": ["duree", "memoire"], "source": '''def doublons(valeurs):
    if not isinstance(valeurs, list):
        raise TypeError("LISTE_REQUISE")
    compte = {}
    for v in valeurs:
        compte[v] = compte.get(v, 0) + 1
    rang = {}
    vus = set()
    for v in valeurs:
        if v in vus:
            rang.setdefault(v, len(rang))
        vus.add(v)
    return sorted((v for v in compte if compte[v] > 1), key=rang.get)
'''},
    "tri": {"annonce": ["duree"], "source": '''def doublons(valeurs):
    if not isinstance(valeurs, list):
        raise TypeError("LISTE_REQUISE")
    t = sorted(valeurs)
    return sorted({a for a, b in zip(t, t[1:]) if a == b})
'''},
    "sans-controle": {"annonce": ["duree", "complexite"], "source": '''def doublons(valeurs):
    vus = set()
    doubles = {}
    for v in valeurs:
        if v in vus:
            doubles[v] = None
        vus.add(v)
    return list(doubles)
'''},
    "compacte": {"annonce": ["duree", "complexite"], "source": '''def doublons(valeurs):
    if not isinstance(valeurs, list):
        raise TypeError("LISTE_REQUISE")
    doubles = []
    [doubles.append(v) for i, v in enumerate(valeurs) if v in valeurs[:i] and v not in doubles]
    return doubles
'''}}
CAS = [{"nom": "ordre", "expression": "doublons([3, 1, 2, 1, 3, 3])", "attendu": [1, 3]}, {"nom": "ordre d'apparition", "expression": "doublons([2, 2, 1, 1])", "attendu": [2, 1]}, {"nom": "vide", "expression": "doublons([])", "attendu": []}, {"nom": "grand", "expression": "doublons(list(range(150)) + list(range(20)))", "attendu": list(range(20))}, {"nom": "refus", "expression": "doublons('abc')", "leve": "TypeError"}]


def etude(tester) -> dict:
    return comparer_propositions(AVANT, PROPOSITIONS, ["doublons"], objectif="détecter les doublons sans changer l'ordre ni le refus des entrées invalides", cas=CAS, gabarit="doublons([V(i) for i in range({n})] + [V(0)])", tailles=[50, 100, 200], tester=tester)
