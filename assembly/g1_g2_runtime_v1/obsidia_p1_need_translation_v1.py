"""P1-FUNCTIONAL-01 : du besoin déclaré au contrat technique (CONSTRUIRE, traducteur sur cinq classes de besoins).

besoin → domaine → contexte → contrat canonique → IR → contrat technique → capacités → candidat → (chaîne CONSTRUIRE) → retour exploitable.
Classes couvertes : ADAPTER_DONNEES, PLANIFIER, REPARER, puis REUNIFIER et WORKFLOW (P1-FUNCTIONAL-02), qui rendent un workflow persistant et non un outil. Toute autre demande est refusée en nommant ce qui manque. Le besoin est STRUCTURÉ : aucune
compréhension libre du langage naturel n'est prétendue. Les cas d'essai viennent du contrat ou d'un organe natif, jamais du code produit.
"""
from __future__ import annotations

import ast
import copy
import json

import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

CLASSES = {"ADAPTER_DONNEES": "adaptateur de données avec validation, à partir d'un contrat de champs", "PLANIFIER": "outil de planification sous dépendances et capacités", "REPARER": "réparation d'une fonction à partir de cas qui échouent",
           "REUNIFIER": "réunification fonctionnelle de plusieurs sources, en propositions", "WORKFLOW": "workflow métier persistant, à partir d'étapes, d'acteurs et de contraintes déclarés"}
_TYPES = {"entier": "isinstance(v, int)", "nombre": "isinstance(v, (int, float))", "texte": "isinstance(v, str)"}


class BesoinRefuse(ValueError):
    pass


# ───────────── ADAPTER_DONNEES ─────────────
def _adaptateur(c: dict) -> tuple[str, list[dict]]:
    champs = c.get("champs") or []
    if not champs or len({x.get("source") for x in champs}) != len(champs) or len({x.get("cible") for x in champs}) != len(champs):
        raise BesoinRefuse("CONTRAT_DE_CHAMPS_INVALIDE")
    ex = c.get("exemple") or {}
    corps, cas = [], [{"nom": "exemple-accepte", "expression": f"adapter([{ex!r}])", "attendu": {"acceptees": [{x["cible"]: ex[x["source"]] for x in champs if x["source"] in ex}], "rejets": []}},
                      {"nom": "ligne-invalide", "expression": "adapter([7])", "attendu": {"acceptees": [], "rejets": [{"ligne": 0, "erreurs": ["LIGNE_INVALIDE"]}]}}, {"nom": "vide", "expression": "adapter([])", "attendu": {"acceptees": [], "rejets": []}}]
    refus = lambda nom, ligne, err: cas.append({"nom": nom, "expression": f"adapter([{ligne!r}])", "attendu": {"acceptees": [], "rejets": [{"ligne": 0, "erreurs": [err]}]}})  # noqa: E731
    for x in champs:
        s, t = x["source"], x.get("type")
        if t not in _TYPES or not all(isinstance(x.get(k), str) and x[k].isidentifier() for k in ("source", "cible")):
            raise BesoinRefuse(f"CHAMP_NON_PRIS_EN_CHARGE:{s}")
        corps += [f"        v = ligne.get({s!r})", "        if v is None:", f"            erreurs.append({s + ':ABSENT'!r})" if x.get("requis", True) else "            pass", f"        elif isinstance(v, bool) or not {_TYPES[t]}:", f"            erreurs.append({s + ':TYPE'!r})"]
        if x.get("requis", True):
            refus(s + "-absent", {k: v for k, v in ex.items() if k != s}, s + ":ABSENT")
        refus(s + "-booleen", {**ex, s: True}, s + ":TYPE")
        refus(s + "-type", {**ex, s: 7 if t == "texte" else "7"}, s + ":TYPE")
        if "min" in x or "max" in x:
            lo, hi = x.get("min"), x.get("max")
            corps += [f"        elif {' or '.join(([f'v < {lo!r}'] if lo is not None else []) + ([f'v > {hi!r}'] if hi is not None else []))}:", f"            erreurs.append({s + ':BORNES'!r})"]
            for n, v in (("min", lo), ("max", hi)):                              # la borne elle-même est acceptée
                if v is not None:
                    l = {**ex, s: v}
                    cas.append({"nom": f"{s}-egal-{n}", "expression": f"adapter([{l!r}])", "attendu": {"acceptees": [{y["cible"]: l[y["source"]] for y in champs if y["source"] in l}], "rejets": []}})
            for n, v in (("sous", None if lo is None else lo - 1), ("sur", None if hi is None else hi + 1)):
                if v is not None:
                    refus(f"{s}-{n}-la-borne", {**ex, s: v}, s + ":BORNES")
        if x.get("valeurs"):
            corps += [f"        elif v not in {tuple(x['valeurs'])!r}:", f"            erreurs.append({s + ':VALEUR'!r})"]
            refus(s + "-valeur", {**ex, s: "\u0000hors-liste"}, s + ":VALEUR")
    cas.append({"nom": "rang-des-rejets", "expression": f"[r['ligne'] for r in adapter([{ex!r}, 7, {ex!r}, 7])['rejets']]", "attendu": [1, 3]})
    sortie = ", ".join(f"{x['cible']!r}: ligne[{x['source']!r}]" for x in champs if x.get("requis", True))
    fac = [y for x in champs if not x.get("requis", True) for y in (f"            if ligne.get({x['source']!r}) is not None:", f"                propre[{x['cible']!r}] = ligne[{x['source']!r}]")]
    src = "\n".join(["def adapter(lignes):", "    acceptees, rejets = [], []", "    for i, ligne in enumerate(lignes):", "        if not isinstance(ligne, dict):", "            rejets.append({'ligne': i, 'erreurs': ['LIGNE_INVALIDE']})", "            continue", "        erreurs = []",
                     *corps, "        if erreurs:", "            rejets.append({'ligne': i, 'erreurs': erreurs})", "        else:", f"            propre = {{{sortie}}}", *fac, "            acceptees.append(propre)", "    return {'acceptees': acceptees, 'rejets': rejets}", ""])
    return src, cas


# ───────────── PLANIFIER ─────────────
_PLANIFICATEUR = '''def _restant(nom, taches, apres, vus):
    if nom in vus:
        return None
    suite = [_restant(x, taches, apres, vus + [nom]) for x in apres[nom]]
    if None in suite:
        return None
    return taches[nom]["duree"] + max(suite + [0])


def _libre(ressource, instant, taches, plan, capacites):
    pris = sum(taches[t]["ressources"].get(ressource, 0) for t, (a, b) in plan.items() if a <= instant < b)
    return capacites.get(ressource, 0) - pris


def planifier(taches, dependances, capacites):
    inconnues = sorted({x for d in dependances for x in d if x not in taches})
    if inconnues:
        return {"etat": "REFUSE", "raisons": ["TACHE_INCONNUE:" + x for x in inconnues], "plan": {}}
    trop = sorted(t for t in taches for r, q in taches[t]["ressources"].items() if q > capacites.get(r, 0))
    if trop:
        return {"etat": "REFUSE", "raisons": ["CAPACITE_INSUFFISANTE:" + x for x in trop], "plan": {}}
    avant = {t: [b for a, b in dependances if a == t] for t in taches}
    apres = {t: [a for a, b in dependances if b == t] for t in taches}
    poids = {t: _restant(t, taches, apres, []) for t in taches}
    if None in poids.values():
        return {"etat": "REFUSE", "raisons": ["DEPENDANCE_CIRCULAIRE"], "plan": {}}
    ordre, plan = sorted(taches, key=lambda t: (-poids[t], t)), {}
    while ordre:
        t = next(x for x in ordre if all(y in plan for y in avant[x]))
        ordre.remove(t)
        pret = max([plan[y][1] for y in avant[t]] + [0])
        instants = sorted({pret} | {b for a, b in plan.values() if b > pret} | {a for a, b in plan.values() if a > pret})
        for debut in instants:
            fin = debut + taches[t]["duree"]
            points = [debut] + [x for x in instants if debut < x < fin]
            if all(_libre(r, p, taches, plan, capacites) >= q for r, q in taches[t]["ressources"].items() for p in points):
                plan[t] = [debut, fin]
                break
    return {"etat": "PROPOSE", "raisons": [], "plan": plan}
'''


def _oracle_plan(taches, deps, capacites) -> dict:
    """Attendu calculé par le planificateur NATIF, sur une vue équivalente. Le code produit doit retrouver le même plan."""
    import obsidia_p1_resources_v1 as R
    at = "2026-01-01T00:00:00Z"
    vue = {"mission_extension": {"missions": [{"mission_ref": "m"}], "tasks": [{"task_ref": t, "mission_ref": "m", "resource_refs": sorted(x["ressources"])} for t, x in taches.items()], "dependencies": [{"from_task_ref": a, "to_task_ref": b} for a, b in deps],
                                 "resource_observations": [{"resource_ref": r, "capacity_value": v, "capacity_unit": "u", "status": "DECLARED", "evidence_refs": ["e"], "valid_from_utc": at, "valid_to_utc": None} for r, v in capacites.items()]}}
    p = R.placer(vue, {t: {"duree_h": x["duree"], "origine": "SUPPOSEE", "ressources": {r: {"quantite": q, "unite": "u"} for r, q in x["ressources"].items()}} for t, x in taches.items()}, at)
    if p["etat"] != "PROPOSE":
        raise BesoinRefuse("PLAN_IMPOSSIBLE:" + ",".join(p["refus"]))
    return {t: [int(y) if float(y).is_integer() else y for y in x] for t, x in p["plan"].items()}


def _planificateur(c: dict) -> tuple[str, list[dict]]:
    T = lambda d, **r: {"duree": d, "ressources": r}  # noqa: E731
    jeux = {"demande": (c["taches"], c["dependances"], c["capacites"]), "chaine": ({"a": T(2, p=1), "b": T(3, p=1)}, [["b", "a"]], {"p": 1}), "parallele": ({"a": T(2, p=1), "b": T(3, p=1), "c": T(1, p=1)}, [], {"p": 2}),
            "losange": ({"a": T(1, p=1), "b": T(4, p=1), "c": T(2, p=2), "d": T(1, p=1)}, [["b", "a"], ["c", "a"], ["d", "b"], ["d", "c"]], {"p": 2}), "deux-ressources": ({"a": T(3, p=1, q=1), "b": T(2, p=1), "c": T(2, q=1)}, [["c", "b"]], {"p": 2, "q": 1})}
    cas = [{"nom": n, "expression": f"planifier({t!r}, {d!r}, {k!r})['plan']", "attendu": _oracle_plan(t, d, k)} for n, (t, d, k) in jeux.items()]
    cas += [{"nom": "cycle", "expression": "planifier({'a': {'duree': 1, 'ressources': {}}, 'b': {'duree': 1, 'ressources': {}}}, [['a', 'b'], ['b', 'a']], {})['raisons']", "attendu": ["DEPENDANCE_CIRCULAIRE"]},
            {"nom": "trop-gourmand", "expression": "planifier({'a': {'duree': 1, 'ressources': {'p': 3}}}, [], {'p': 2})['raisons']", "attendu": ["CAPACITE_INSUFFISANTE:a"]}, {"nom": "ressource-absente", "expression": "planifier({'a': {'duree': 1, 'ressources': {'z': 1}}}, [], {})['etat']", "attendu": "REFUSE"}, {"nom": "besoin-nul", "expression": "planifier({'a': {'duree': 1, 'ressources': {'z': 0}}}, [], {})['plan']", "attendu": {"a": [0, 1]}},
            {"nom": "inconnue", "expression": "planifier({}, [['x', 'y']], {})['etat']", "attendu": "REFUSE"}]
    return _PLANIFICATEUR, cas


# ───────────── REPARER ─────────────
_COMPARE = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
_BINAIRE = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add}


def variantes(source: str, fonction: str, plafond: int = 150) -> dict[str, str]:
    """Une seule modification par variante : comparaison, opérateur, constante entière ±1, et/ou. Ordre du texte, donc reproductible."""
    out: dict[str, str] = {}

    def essayer(etiquette, changer):
        a = ast.parse(source)
        f = next((n for n in a.body if isinstance(n, ast.FunctionDef) and n.name == fonction), None)
        if f is None:
            raise BesoinRefuse("FONCTION_ABSENTE:" + fonction)
        ns = [n for n in ast.walk(f)]
        if changer(ns) and len(out) < plafond:
            out[etiquette] = ast.unparse(a) + "\n"
    n = len(list(ast.walk(ast.parse(source))))
    for i in range(n):
        def cmp(ns, i=i):
            x = ns[i] if i < len(ns) else None
            if isinstance(x, ast.Compare) and len(x.ops) == 1 and type(x.ops[0]) in _COMPARE:
                x.ops[0] = _COMPARE[type(x.ops[0])]()
                return True

        def bin_(ns, i=i):
            x = ns[i] if i < len(ns) else None
            if isinstance(x, ast.BinOp) and type(x.op) in _BINAIRE:
                x.op = _BINAIRE[type(x.op)]()
                return True

        def boo(ns, i=i):
            x = ns[i] if i < len(ns) else None
            if isinstance(x, ast.BoolOp):
                x.op = ast.Or() if isinstance(x.op, ast.And) else ast.And()
                return True

        def const(d):
            def g(ns, i=i):
                x = ns[i] if i < len(ns) else None
                if isinstance(x, ast.Constant) and type(x.value) is int:
                    x.value += d
                    return True
            return g
        for nom, ch in (("comparaison", cmp), ("operateur", bin_), ("logique", boo), ("constante+1", const(1)), ("constante-1", const(-1))):
            essayer(f"{nom}@{i}", ch)
    return out


_BANC = '''
import signal


def _stop(*a):
    raise TimeoutError()


def bon(source, cas):
    signal.signal(signal.SIGALRM, _stop)
    signal.setitimer(signal.ITIMER_REAL, 1)
    try:
        ns = {}
        exec(source, ns)
        return all(eval(c["expression"], ns) == c["attendu"] for c in cas)
    except Exception:
        return False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
'''


def reparer(c: dict) -> dict:
    """Cherche UNE modification qui satisfait tous les cas, dans le bac à sable. Plusieurs réponses : la réparation est ambiguë et rendue à une personne."""
    import obsidia_p1_engineering_projects_v1 as EP
    src, cas = c["source"], c["cas"]
    vs = {"origine": src, **variantes(src, c["fonction"])}
    r = N._muet(EP.run_sandbox_tests, _BANC, [{"nom": n, "expression": f"bon({s!r}, {cas!r})", "attendu": True} for n, s in vs.items()])
    if r["status"] not in ("ALL_PASS", "FAILED") or r.get("load_error"):
        raise BesoinRefuse("BAC_A_SABLE:" + r["status"])
    bons = [x["name"] for x in r["results"] if x["status"] == "PASS"]
    if "origine" in bons:
        return {"etat": "RIEN_A_REPARER", "essayees": len(vs) - 1, "source": None, "raisons": ["la fonction satisfait déjà tous les cas"]}
    if len(bons) != 1:
        return {"etat": "REPARATION_AMBIGUE" if bons else "REPARATION_INTROUVABLE", "essayees": len(vs) - 1, "source": None, "reponses": bons, "raisons": [f"{len(bons)} modification(s) satisfont les cas : " + ("ajouter un cas qui les départage" if bons else "le défaut dépasse une modification élémentaire")]}
    return {"etat": "REPARATION_CANDIDATE", "essayees": len(vs) - 1, "source": vs[bons[0]], "modification": bons[0], "raisons": [], "limite": "correcte sur les cas fournis ; au-delà, rien n'est démontré"}


# ───────────── traduction ─────────────
def traduire(besoin: dict, *, org: dict | None = None, mandat: dict | None = None) -> dict:
    """Rend le contrat de construction et la trace de chaque niveau ; aucun code n'est exécuté ici, sauf la recherche de réparation (confinée)."""
    from obsidia_domain_translator_v0 import canonicalize_product_request
    from obsidia_p1_capability_resolver_v1 import resolve_capability
    b, trace = copy.deepcopy(besoin), []
    classe, contrat = b.get("classe"), b.get("contrat")
    if classe not in CLASSES:
        raise BesoinRefuse(f"CLASSE_NON_COUVERTE:{classe} (couvertes : {', '.join(CLASSES)})")
    if not b.get("objectif") or not isinstance(contrat, dict):
        raise BesoinRefuse("BESOIN_INCOMPLET:" + ("contrat" if b.get("objectif") else "objectif"))
    trace.append(["BESOIN", b["objectif"]])
    trace.append(["DOMAINE", CLASSES[classe]])
    sujet = org["actor_assignment_extension"]["organization_id"] if org else "client:org:lab"
    dem = canonicalize_product_request({"schema": "OBSIDIA_PRODUCT_REQUEST_V1", "request_id": "p1-" + N._sha(b)[:12], "domain": "p1_construction", "intent": str(b["objectif"])[:200], "operation": "create_work_item", "actor_ref": str(b.get("acteur", "client:lab:1")), "organization_ref": sujet, "purpose": "laboratoire", "jurisdiction_ref": "client:lab:site"})
    trace.append(["CONTEXTE ET CONTRAT CANONIQUE", dem.get("status")])
    if dem.get("status") in ("HOLD", "REJECTED", None) or dem.get("execution_authorized") is not False:
        raise BesoinRefuse("DEMANDE_NON_CANONIQUE:" + str(dem.get("reason")))
    rep = U.representer({"classe": classe, "contrat": json.loads(json.dumps(contrat))}, source_ref="p1:besoin")
    trace.append(["REPRESENTATION INTERMEDIAIRE", f"{rep['termes']} termes"])
    if classe in ("REUNIFIER", "WORKFLOW"):                                    # le résultat est une mission à confier au service, pas un outil à construire
        import obsidia_p1_business_workflow_v1 as BW
        import obsidia_p1_functional_reunification_v1 as RF
        try:
            r = {"analyse": RF.contrat(contrat), "workflow": RF.mission(contrat)} if classe == "REUNIFIER" else BW.composer(contrat, org=org)
        except (RF.DemandeRefusee, BW.WorkflowRefuse) as exc:
            raise BesoinRefuse(str(exc)) from exc
        if r["analyse"].get("domaines"):
            trace.append(["DOMAINES METIERS", ", ".join(r["analyse"]["domaines"])])
        trace += [["CONTRAT TECHNIQUE", f"{len(r['workflow']['etapes'])} étapes"], ["COMPOSITION", "besoin → workflow natif → mission.creer → ordonnanceur"]]
        return {"classe": classe, "trace": trace, "workflow": r["workflow"], "analyse": r["analyse"], "ir_sha256": rep["graphe_sha256"], "autorise": False, "limites": "un workflow valide n'est pas un workflow autorisé"}
    extra = {}
    if classe == "ADAPTER_DONNEES":
        src, cas = _adaptateur(contrat)
        fs = ["adapter"]
    elif classe == "PLANIFIER":
        src, cas = _planificateur(contrat)
        fs = ["planifier"]
    else:
        extra = reparer(contrat)
        if extra["etat"] != "REPARATION_CANDIDATE":
            raise BesoinRefuse(extra["etat"] + ":" + ";".join(extra["raisons"]))
        src, cas, fs = extra["source"], contrat["cas"], [contrat["fonction"]]
    trace.append(["CONTRAT TECHNIQUE", f"{len(cas)} cas, attendus tirés " + {"ADAPTER_DONNEES": "du contrat de champs", "PLANIFIER": "du planificateur natif", "REPARER": "de la demande"}[classe]])
    cap = resolve_capability(source_format="PYTHON_SOURCE", mandate=mandat)
    trace.append(["CAPACITES", cap["status"] + (":" + cap["reason"] if cap.get("reason") else "")])
    if cap["status"] != "CAPABILITY_SELECTION_CANDIDATE":
        raise BesoinRefuse("CAPACITE_REFUSEE:" + str(cap.get("reason")))
    trace.append(["COMPOSITION", "besoin → chaîne CONSTRUIRE → bac à sable → relecture humaine"])
    return {"classe": classe, "trace": trace, "besoin": {"nom": classe.lower().replace("_", "-"), "titre": CLASSES[classe], "objectif": b["objectif"], "formats": ["PYTHON_SOURCE"], "cible": f"periphery/agents/p1_lab_{fs[0]}.py", "fonctions": fs, "source": src, "cas": cas}, "ir_sha256": rep["graphe_sha256"], "reparation": {k: v for k, v in extra.items() if k != "source"} or None,
            "limites": "besoin structuré, cinq classes ; aucune équivalence de sens n'est affirmée"}
