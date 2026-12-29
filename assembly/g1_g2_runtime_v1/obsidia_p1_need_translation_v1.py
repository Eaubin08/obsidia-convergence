"""P1-FUNCTIONAL-01 : du besoin déclaré au contrat technique (CONSTRUIRE, traducteur sur cinq classes de besoins).

besoin → domaine → contexte → contrat canonique → IR → contrat technique → capacités → candidat → (chaîne CONSTRUIRE) → retour exploitable.
Classes couvertes : ADAPTER_DONNEES, PLANIFIER, REPARER, puis REUNIFIER et WORKFLOW (P1-FUNCTIONAL-02), qui rendent un workflow persistant et non un outil ; puis APPLICATION, EVOLUER, OPTIMISER et
COMPOSER (P1-FUNCTIONAL-03). `inverser` ramène un workflow ou un outil au besoin et nomme ce qui ne revient pas. Toute autre demande est refusée en nommant ce qui manque. Le besoin est STRUCTURÉ : aucune
compréhension libre du langage naturel n'est prétendue. Les cas d'essai viennent du contrat ou d'un organe natif, jamais du code produit.
"""
from __future__ import annotations

import ast
import copy
import json

import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

CLASSES = {"ADAPTER_DONNEES": "adaptateur de données avec validation, à partir d'un contrat de champs", "PLANIFIER": "outil de planification sous dépendances et capacités", "REPARER": "réparation d'une fonction à partir de cas qui échouent",
           "REUNIFIER": "réunification fonctionnelle de plusieurs sources, en propositions", "WORKFLOW": "workflow métier persistant, à partir d'étapes, d'acteurs et de contraintes déclarés",
           "APPLICATION": "outil de gestion construit depuis un modèle déclaré (entités, états, indicateurs)", "EVOLUER": "nouvelle version d'un outil de gestion, avec migration de ses données", "OPTIMISER": "optimisation d'une organisation sur ses données, sous contraintes", "COMPOSER": "plusieurs besoins réunis en une mission"}
MISSIONS = ("REUNIFIER", "WORKFLOW", "OPTIMISER", "COMPOSER")                  # classes qui rendent un workflow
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


def _signature(avant: str, apres: str, fonction: str) -> str:
    """Une réparation fournie garde les fonctions et les paramètres : sinon ce n'est pas une réparation."""
    lire = lambda t: {n.name: ast.dump(n.args) for n in ast.parse(t).body if isinstance(n, ast.FunctionDef)}  # noqa: E731
    try:
        a, b = lire(avant), lire(apres)
    except SyntaxError as exc:
        raise BesoinRefuse("PROPOSITION_ILLISIBLE:" + str(exc.msg)) from exc
    if fonction not in a:
        raise BesoinRefuse("FONCTION_ABSENTE:" + fonction)
    if x := [n for n in a if a[n] != b.get(n)]:
        raise BesoinRefuse("PROPOSITION_CHANGE_LE_CONTRAT:" + ",".join(x))
    return apres


def reparer(c: dict) -> dict:
    """Cherche UNE modification qui satisfait tous les cas, dans le bac à sable. Plusieurs réponses : la réparation est ambiguë et rendue à une personne."""
    import obsidia_p1_engineering_projects_v1 as EP
    src, cas, prop = c["source"], c["cas"], c.get("proposition")
    vs = {"origine": src, **variantes(src, c["fonction"])}
    if prop is not None:                                                       # réparation apportée de l'extérieur : même épreuve, et l'on dit si P1 l'aurait trouvée seul
        vs["proposition"] = _signature(src, prop, c["fonction"])
    r = N._muet(EP.run_sandbox_tests, _BANC, [{"nom": n, "expression": f"bon({s!r}, {cas!r})", "attendu": True} for n, s in vs.items()])
    if r["status"] not in ("ALL_PASS", "FAILED") or r.get("load_error"):
        raise BesoinRefuse("BAC_A_SABLE:" + r["status"])
    bons = [x["name"] for x in r["results"] if x["status"] == "PASS"]
    if "origine" in bons:
        return {"etat": "RIEN_A_REPARER", "essayees": len(vs) - 1, "source": None, "raisons": ["la fonction satisfait déjà tous les cas"]}
    if prop is not None:
        seul = [x for x in bons if x != "proposition"]
        if "proposition" not in bons:
            return {"etat": "PROPOSITION_REFUSEE", "origine_de_la_reparation": "FOURNIE", "essayees": len(vs) - 1, "source": None, "raisons": ["la réparation fournie ne satisfait pas tous les cas"], "trouvees_par_p1": seul}
        return {"etat": "REPARATION_CANDIDATE", "origine_de_la_reparation": "FOURNIE", "essayees": len(vs) - 1, "source": prop, "modification": "proposition", "trouvees_par_p1": seul, "raisons": [], "limite": "correcte sur les cas fournis ; au-delà, rien n'est démontré"}
    if len(bons) != 1:
        return {"etat": "REPARATION_AMBIGUE" if bons else "REPARATION_INTROUVABLE", "essayees": len(vs) - 1, "source": None, "reponses": bons, "raisons": [f"{len(bons)} modification(s) satisfont les cas : " + ("ajouter un cas qui les départage" if bons else "le défaut dépasse une modification élémentaire")]}
    return {"etat": "REPARATION_CANDIDATE", "origine_de_la_reparation": "DECOUVERTE", "essayees": len(vs) - 1, "source": vs[bons[0]], "modification": bons[0], "raisons": [], "limite": "correcte sur les cas fournis ; au-delà, rien n'est démontré"}


# ───────────── APPLICATION, EVOLUER ─────────────
def _application(c: dict) -> tuple[str, list[dict], list[str], dict]:
    """{modele} → construction ; {modele, choix} → la voie retenue par `construction.choisir` (adapter, faire évoluer, composer ou construire)."""
    import obsidia_p1_business_apps_v1 as A
    m, x = c.get("modele"), c.get("choix") or {"voie": "CONSTRUIRE"}
    if set(c) - {"modele", "choix"} or not isinstance(m, dict):
        raise BesoinRefuse("CONTRAT_D_APPLICATION_ILLISIBLE")
    d: dict = {}
    if x["voie"] == "EVOLUER":
        src, cas, fs, d = A.evoluer({"avant": x["modele"], "apres": m})
    elif x["voie"] == "ADAPTER":
        src, cas, fs = A.adapter(x["modele"], x["correspondance"])
    elif x["voie"] in ("COMPOSER", "CONSTRUIRE"):
        src, cas, fs = A.registre(x["modele"] if x["voie"] == "COMPOSER" else m)
    else:
        raise BesoinRefuse("RIEN_A_CONSTRUIRE:" + x["voie"])
    if x["voie"] in ("ADAPTER", "COMPOSER"):                                   # le besoin lui-même est rejoué, pas seulement l'outil qu'on y a trouvé
        A.verifier(m)
        cas = [*cas, A._inclus(m)]
    return src, cas, fs, {"voie": x["voie"], "outils": x.get("outils", []), **({"difference": d} if d else {})}


# ───────────── OPTIMISER, COMPOSER ─────────────
def _optimisation(c: dict) -> dict:
    """Contrat d'optimisation → contrat de workflow. `lectures` : étapes de lecture déclarées avant l'optimisation ; `tables` y renvoie."""
    import obsidia_p1_domain_optimization_v1 as OP
    if x := sorted(set(c) - {"acteurs", "optimisation", "lectures", "tables", "controle", "executions", "entrees"}):
        raise BesoinRefuse("CHAMP_INCONNU:" + ",".join(x))
    if not c.get("tables"):
        try:
            OP.verifier(c["optimisation"])
        except (OP.OptimisationRefusee, KeyError) as exc:
            raise BesoinRefuse(str(exc)) from exc
    elif c["optimisation"].get("domaine") not in OP.DOMAINES:
        raise BesoinRefuse(f"DOMAINE_NON_COUVERT:{c['optimisation'].get('domaine')}")
    a = c["acteurs"]
    if len(set(a.values())) < 2:
        raise BesoinRefuse("QUALIFICATION_PAR_LA_MEME_PERSONNE")
    r = list(a)[:2]
    return {"objectif": c["optimisation"].get("objectif") or "optimiser", "acteurs": a, "entrees": {**(c.get("entrees") or {}), "contrat": c["optimisation"]}, "etapes": [*(c.get("lectures") or []), *OP.etapes({"$entree": "contrat"}, roles=(r[0], r[1]), tables=c.get("tables"), controle=c.get("controle"), executions=c.get("executions"))],
            "livrables": ["restitution"], "reussite": [{"etape": "qualification", "champ": "verdict", "egal": "QUALIFIEES_EN_LABORATOIRE"}, {"etape": "restitution", "champ": "nature", "egal": "PROPOSITIONS"}],
            "contraintes": [{"type": "SEPARATION", "a": "propositions", "b": "qualification"}, {"type": "APPROBATION_AVANT", "a": "restitution"}, {"type": "AVANT", "a": "mesure", "b": "restitution"}]}


def _prefixer(c: dict, p: str) -> dict:
    """Les mêmes étapes sous un nom qui ne peut pas en rencontrer un autre. Tout renvoi suit : sinon une étape en lirait une autre."""
    n = lambda i: p + "-" + i  # noqa: E731

    def suivre(v):
        if isinstance(v, dict):
            return {k: n(x) if k == "$de" else n(x) if k == "$entree" else suivre(x) for k, x in v.items()}
        return [suivre(x) for x in v] if isinstance(v, list) else v
    ets = []
    for t in c["etapes"]:
        e = suivre(t.get("entree") or {})
        if t.get("action") == "composition.qualifier":
            e = {**e, "operations": {n(k): v for k, v in e["operations"].items()}}
        if t.get("action") == "incident.examiner":                             # trois fonctions nomment des étapes dans leurs données
            e = {**e, "preuves": [n(x) for x in e["preuves"]], "contributions": [{**x, "preuves": [n(y) for y in x["preuves"]]} for x in e["contributions"]]}
        if t.get("action") == "optimisation.etape" and e.get("executions"):
            e = {**e, "executions": {k: {**x, "etape": n(x["etape"])} for k, x in e["executions"].items()}}
        ets.append({**t, "id": n(t["id"]), **({"entree": e} if t.get("entree") else {}), **({"depend_de": [n(x) for x in t["depend_de"]]} if t.get("depend_de") else {}), **({"si": {**t["si"], "de": n(t["si"]["de"])}} if t.get("si") else {}),
                    **{k: {a: x if x == "$mandat" else n(x) for a, x in t[k].items()} for k in ("preuves", "constats") if t.get(k)}, **({"exception": {**t["exception"], "alors": n(t["exception"]["alors"])}} if t.get("exception") else {})})
    return {**c, "etapes": ets, "entrees": {n(k): v for k, v in (c.get("entrees") or {}).items()}, "livrables": [n(x) for x in c["livrables"]], "reussite": [{**x, "etape": n(x["etape"])} for x in c["reussite"]], "contraintes": [{**k, **{y: n(k[y]) for y in ("a", "b") if k.get(y)}} for k in c.get("contraintes") or []]}


def _en_workflow(b: dict) -> dict:
    """Tout besoin → un contrat de workflow. Un outil à construire devient : contrat, construction, essai."""
    cl, c = b.get("classe"), b.get("contrat")
    if cl == "WORKFLOW":
        return c
    if cl == "OPTIMISER":
        return _optimisation(c)
    if cl == "COMPOSER":
        return _composition(c)
    if cl not in CLASSES or cl == "REUNIFIER":
        raise BesoinRefuse(f"BESOIN_NON_COMPOSABLE:{cl}")
    a, d = b.get("acteurs") or {}, lambda i, x: {"$de": i, "champ": x}
    if len(a) < 2:
        raise BesoinRefuse("ACTEURS_ABSENTS_POUR_UN_OUTIL")
    x, y = list(a)[:2]
    ap = b.get("appels") or []
    return {"objectif": b["objectif"], "acteurs": a, "livrables": ["construire"], "reussite": [{"etape": "construire"}, *([{"etape": "essayer"}] if ap else [])], "contraintes": [{"type": "SEPARATION", "a": "construire", "b": "essayer"}] if ap else [],
            "etapes": [{"id": "contrat", "role": x, "action": "besoin.composer", "entree": {"besoin": {k: v for k, v in b.items() if k in ("classe", "objectif", "contrat")}}}, {"id": "construire", "role": x, "action": "outil.construire", "entree": {"besoin": d("contrat", "besoin")}},
                       *([{"id": "essayer", "role": y, "action": "outil.executer", "entree": {"source": d("construire", "candidat"), "appels": ap}}] if ap else [])]}


def _poser(e, chemin: str, v) -> None:
    *av, der = chemin.split(".")
    try:
        for k in av:
            e = e[int(k)] if isinstance(e, list) else e.setdefault(k, {})
            if isinstance(e, dict) and {"$de", "$entree"} & set(e):            # le renvoi remplacera tout : la valeur posée ici disparaîtrait sans bruit
                raise BesoinRefuse("LIEN_DANS_UN_RENVOI:" + chemin)
        e[int(der) if isinstance(e, list) else der] = v
    except BesoinRefuse:
        raise
    except (IndexError, ValueError, TypeError, AttributeError) as exc:
        raise BesoinRefuse("LIEN_ILLISIBLE:" + chemin) from exc


def _composition(c: dict) -> dict:
    """{besoins: {nom: besoin}, liens: [{de: nom.étape, champ, vers: nom.étape, entree}]}. Un même rôle tenu par deux personnes, ou deux bornes contraires, arrêtent la composition."""
    if x := sorted(set(c) - {"besoins", "liens", "contraintes", "bornes"}):
        raise BesoinRefuse("CHAMP_INCONNU:" + ",".join(x))
    if len(c.get("besoins") or {}) < 2:
        raise BesoinRefuse("COMPOSITION_D_UN_SEUL_BESOIN")
    out: dict = {"objectif": " ; ".join(str(b.get("objectif")) for b in c["besoins"].values()), "acteurs": {}, "etapes": [], "entrees": {}, "livrables": [], "reussite": [], "contraintes": [], "domaines": []}
    for nom, b in c["besoins"].items():
        w = _prefixer(_en_workflow(b), nom)
        if x := [r for r, a in w["acteurs"].items() if out["acteurs"].get(r, a) != a]:
            raise BesoinRefuse(f"BESOINS_INCOMPATIBLES:le rôle {x[0]} désigne deux personnes")
        out["acteurs"] |= w["acteurs"]
        for k in ("etapes", "livrables", "reussite", "contraintes", "domaines"):
            out[k] += w.get(k) or []
        out["entrees"] |= w["entrees"]
    bornes: dict = {}
    for b in c.get("bornes") or []:                                            # exigences portées par plusieurs besoins sur la même grandeur
        lo, hi = bornes.get(b["grandeur"], (None, None))
        bornes[b["grandeur"]] = (max(x for x in (lo, b.get("au_moins")) if x is not None) if (lo, b.get("au_moins")) != (None, None) else None, min(x for x in (hi, b.get("au_plus")) if x is not None) if (hi, b.get("au_plus")) != (None, None) else None)
    if x := [g for g, (lo, hi) in bornes.items() if lo is not None and hi is not None and lo > hi]:
        raise BesoinRefuse(f"BESOINS_INCOMPATIBLES:{x[0]} devrait valoir au moins {bornes[x[0]][0]} et au plus {bornes[x[0]][1]}")
    par_id = {t["id"]: t for t in out["etapes"]}
    for l in c.get("liens") or []:
        de, vers = (str(l.get(k, "")).replace(".", "-", 1) for k in ("de", "vers"))
        if not {de, vers} <= set(par_id):
            raise BesoinRefuse(f"LIEN_SANS_ETAPE:{l.get('de')}->{l.get('vers')}")
        if l.get("entree"):
            t = par_id[vers]
            t["entree"] = copy.deepcopy(t.get("entree") or {})
            _poser(t["entree"], l["entree"], {"$de": de, "champ": l.get("champ", "")})
        else:
            par_id[vers]["depend_de"] = [*par_id[vers].get("depend_de", []), de]
    out["contraintes"] += [{**k, **{y: str(k[y]).replace(".", "-", 1) for y in ("a", "b") if k.get(y)}} for k in c.get("contraintes") or []]
    return {k: v for k, v in out.items() if v or k not in ("domaines", "contraintes")}


# ───────────── retour vers le besoin ─────────────
def inverser(x: dict) -> dict:
    """{workflow} ou {source} → besoin, et la liste de ce que la forme technique ne porte plus. Rien n'est inventé pour combler une perte."""
    if x.get("source"):
        for n in ast.parse(x["source"]).body:
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MODELE":
                m = ast.literal_eval(n.value)
                return {"classe": "APPLICATION", "contrat": {"modele": m}, "pertes": ["objectif", "exemples", "cas"], "complet": False, "suite": "exemples à fournir de nouveau : ils servaient aux essais, pas au programme"}
        raise BesoinRefuse("NON_INVERSIBLE:le programme ne porte pas son modèle")
    ets = (x.get("workflow") or {}).get("etapes")
    if not ets:
        raise BesoinRefuse("NON_INVERSIBLE:aucune étape")
    roles = {a: "role-" + str(i + 1) for i, a in enumerate(dict.fromkeys(t["acteur"] for t in ets))}
    out = []
    for t in ets:
        e = copy.deepcopy(t["entree"])
        n = {"id": t["id"], "role": roles[t["acteur"]], "depend_de": list(t["depend_de"]), **{k: copy.deepcopy(t[k]) for k in ("si", "ressources", "duree_supposee_h", "delegation", "approbation") if t.get(k)}}
        if t["fonction"] == "metier.operer":
            n |= {"operation": {"domaine": e["domaine"], "nom": e["operation"]}, "entree": e["donnees"], **{k: e[k] for k in ("preuves", "constats") if e.get(k)}}
        else:
            n |= {"action": t["fonction"], "entree": e}
        out.append(n)
    lus = {d for t in ets for d in t["depend_de"]}
    fin = [t["id"] for t in ets if t["id"] not in lus]
    packs = list({t["entree"]["pack"]["domain_id"]: t["entree"]["pack"] for t in ets if t["fonction"] == "metier.operer" and t["entree"].get("pack")}.values())
    c = {"objectif": "RETROUVE_DEPUIS_LE_WORKFLOW", "acteurs": {r: a for a, r in roles.items()}, "etapes": out, "livrables": fin, "reussite": [{"etape": i} for i in fin], **({"domaines": packs} if packs else {})}
    return {"classe": "WORKFLOW", "objectif": c["objectif"], "contrat": c, "pertes": ["objectif", "noms des rôles", "noms des entrées", "livrables et conditions de réussite", "contraintes déclarées (l'ordre et les personnes, eux, sont dans les étapes)"], "complet": False}


def conservation(besoin: dict, traduit: dict, *, org: dict | None = None) -> dict:
    """Aller et retour : ce que le workflow garde du besoin, vérifié sur le workflow lui-même. Une perte est nommée, jamais compensée."""
    import obsidia_p1_business_workflow_v1 as BW
    c, w = _en_workflow(besoin), traduit["workflow"]
    par_id, ko = {t["id"]: t for t in w["etapes"]}, []
    retour = BW.composer(inverser({"workflow": w})["contrat"], org=org)["workflow"]
    if N._sha(retour) != N._sha(w):
        ko.append("RETOUR_DIFFERENT:" + ",".join(t["id"] for t, u in zip(w["etapes"], retour["etapes"]) if t != u))
    g = BW.graphe(w["etapes"])
    tenues = []
    for k in c.get("contraintes") or []:
        a, b = par_id.get(k["a"]), par_id.get(k.get("b"))
        ok = a is not None and (BW.CR.atteignabilite(g, k["a"], k["b"])["vraie"] if k["type"] == "AVANT" and b else a["acteur"] != b["acteur"] if k["type"] == "SEPARATION" and b else k["type"] == "APPROBATION_AVANT" and (bool(a.get("approbation")) or any(t.get("approbation") and BW.CR.atteignabilite(g, t["id"], k["a"])["vraie"] for t in w["etapes"])))
        (tenues if ok else ko).append(k if ok else f"CONTRAINTE_PERDUE:{k}")
    resp = {t["id"]: c["acteurs"][t["role"]] for t in c["etapes"]}
    ko += [f"RESPONSABLE_CHANGE:{i}" for i, a in resp.items() if par_id.get(i, {}).get("acteur") != a]
    ko += [f"MANDAT_OU_DOMAINE_PERDU:{t['id']}" for t in c["etapes"] if t.get("operation") and par_id[t["id"]]["entree"].get("operation") != t["operation"]["nom"]]
    texte = json.dumps(c["etapes"], ensure_ascii=False)
    pertes = [f"ENTREE_NON_CONSOMMEE:{k}" for k in c.get("entrees") or {} if json.dumps({"$entree": k}, ensure_ascii=False)[1:-1] not in texte] + [f"ROLE_SANS_ETAPE:{r}" for r in c["acteurs"] if r not in {t["role"] for t in c["etapes"]}]
    return {"conserve": not ko, "ecarts": ko, "contraintes": [len(tenues), len(c.get("contraintes") or [])], "identites": sorted(set(resp.values())), "responsabilites": len(resp), "operations_metier": sum(bool(t.get("operation")) for t in c["etapes"]), "pertes": pertes}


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
    if b.get("effets_reels"):
        raise BesoinRefuse("HORS_PERIMETRE:" + ",".join(b["effets_reels"]) + " : un effet réel relève de KX108, qui répond HOLD")
    trace.append(["BESOIN", b["objectif"]])
    trace.append(["DOMAINE", CLASSES[classe]])
    sujet = org["actor_assignment_extension"]["organization_id"] if org else "client:org:lab"
    dem = canonicalize_product_request({"schema": "OBSIDIA_PRODUCT_REQUEST_V1", "request_id": "p1-" + N._sha(b)[:12], "domain": "p1_construction", "intent": str(b["objectif"])[:200], "operation": "create_work_item", "actor_ref": str(b.get("acteur", "client:lab:1")), "organization_ref": sujet, "purpose": "laboratoire", "jurisdiction_ref": "client:lab:site"})
    trace.append(["CONTEXTE ET CONTRAT CANONIQUE", dem.get("status")])
    if dem.get("status") in ("HOLD", "REJECTED", None) or dem.get("execution_authorized") is not False:
        raise BesoinRefuse("DEMANDE_NON_CANONIQUE:" + str(dem.get("reason")))
    rep = U.representer({"classe": classe, "contrat": json.loads(json.dumps(contrat))}, source_ref="p1:besoin")
    trace.append(["REPRESENTATION INTERMEDIAIRE", f"{rep['termes']} termes"])
    if classe in MISSIONS:                                    # le résultat est une mission à confier au service, pas un outil à construire
        import obsidia_p1_business_workflow_v1 as BW
        import obsidia_p1_functional_reunification_v1 as RF
        try:
            r = {"analyse": RF.contrat(contrat), "workflow": RF.mission(contrat)} if classe == "REUNIFIER" else BW.composer(_en_workflow(b), org=org)
        except (RF.DemandeRefusee, BW.WorkflowRefuse) as exc:
            raise BesoinRefuse(str(exc)) from exc
        if r["analyse"].get("domaines"):
            trace.append(["DOMAINES METIERS", ", ".join(r["analyse"]["domaines"])])
        trace += [["CONTRAT TECHNIQUE", f"{len(r['workflow']['etapes'])} étapes"], ["COMPOSITION", "besoin → workflow natif → mission.creer → ordonnanceur"]]
        cons = None
        if classe != "REUNIFIER":
            cons = conservation(b, r, org=org)
            trace.append(["CONSERVATION", "contraintes, personnes et opérations retrouvées" if cons["conserve"] else "PERTE:" + ";".join(cons["ecarts"])[:200]])
            if not cons["conserve"]:
                raise BesoinRefuse("TRADUCTION_QUI_PERD:" + ";".join(cons["ecarts"])[:300])
        return {"classe": classe, "trace": trace, **({"conservation": cons} if cons else {}), "workflow": r["workflow"], "analyse": r["analyse"], "ir_sha256": rep["graphe_sha256"], "autorise": False, "limites": "un workflow valide n'est pas un workflow autorisé"}
    extra = {}
    if classe == "ADAPTER_DONNEES":
        src, cas = _adaptateur(contrat)
        fs = ["adapter"]
    elif classe in ("APPLICATION", "EVOLUER"):
        import obsidia_p1_business_apps_v1 as A
        try:
            src, cas, fs, extra = _application(contrat) if classe == "APPLICATION" else (*A.evoluer(contrat)[:3], {"voie": "EVOLUER", "difference": A.difference(contrat["avant"], contrat["apres"])})
        except (A.ModeleRefuse, KeyError) as exc:
            raise BesoinRefuse(str(exc) if isinstance(exc, A.ModeleRefuse) else "CONTRAT_INCOMPLET:" + str(exc)) from exc
    elif classe == "PLANIFIER":
        src, cas = _planificateur(contrat)
        fs = ["planifier"]
    else:
        extra = reparer(contrat)
        if extra["etat"] != "REPARATION_CANDIDATE":
            raise BesoinRefuse(extra["etat"] + ":" + ";".join(extra["raisons"]))
        src, cas, fs = extra["source"], contrat["cas"], [contrat["fonction"]]
    trace.append(["CONTRAT TECHNIQUE", f"{len(cas)} cas, attendus tirés " + {"ADAPTER_DONNEES": "du contrat de champs", "PLANIFIER": "du planificateur natif", "REPARER": "de la demande", "APPLICATION": "du modèle déclaré", "EVOLUER": "des deux modèles et des données migrées"}[classe]])
    cap = resolve_capability(source_format="PYTHON_SOURCE", mandate=mandat)
    trace.append(["CAPACITES", cap["status"] + (":" + cap["reason"] if cap.get("reason") else "")])
    if cap["status"] != "CAPABILITY_SELECTION_CANDIDATE":
        raise BesoinRefuse("CAPACITE_REFUSEE:" + str(cap.get("reason")))
    trace.append(["COMPOSITION", "besoin → chaîne CONSTRUIRE → bac à sable → relecture humaine"])
    return {"classe": classe, "trace": trace, "besoin": {"nom": classe.lower().replace("_", "-"), "titre": CLASSES[classe], "objectif": b["objectif"], "formats": ["PYTHON_SOURCE"], "cible": f"periphery/agents/p1_lab_{'application' if classe in ('APPLICATION', 'EVOLUER') else fs[0]}.py", "fonctions": fs, "source": src, "cas": cas}, "ir_sha256": rep["graphe_sha256"], "reparation": ({k: v for k, v in extra.items() if k != "source"} or None) if classe == "REPARER" else None, **({"voie": extra} if classe in ("APPLICATION", "EVOLUER") else {}),
            "limites": "besoin structuré, neuf classes ; aucune équivalence de sens n'est affirmée"}
