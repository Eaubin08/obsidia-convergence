"""P1-FUNCTIONAL-02 : classe de besoin RÉUNIFICATION FONCTIONNELLE.

demande structurée → INVENTORIER → CLASSER → COMPARER → PROPOSER → COMPOSER EN LABORATOIRE → QUALIFIER → PRÉSENTER À LA GOUVERNANCE.
NON SOUVERAIN : une demande de réunification n'autorise aucune modification. Les sources sont des TEXTES fournis dans le contrat ; rien n'est lu ni écrit dans
un chantier. Un nom identique n'est jamais une équivalence ; une empreinte identique ne suffit pas si les dépendances diffèrent. Rien n'est écarté en silence.
Comparaisons : moteurs natifs de Codex 2 (équivalence arithmétique) et bac à sable natif (comportement observé sur des cas).
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import re

import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

CHAMPS = {"sources", "proteger", "cas", "contraintes", "divergences_connues", "conditions_de_qualification", "conditions_d_arret"}
ETAPES = ("INVENTORIER", "CLASSER", "COMPARER", "PROPOSER", "COMPOSER", "QUALIFIER", "PRESENTER")
RELATIONS = {
    "EMPREINTE_IDENTIQUE": "même définition et mêmes dépendances, à l'octet de l'arbre près", "STRUCTURE_IDENTIQUE": "même définition, au nom des paramètres et variables près, mêmes dépendances",
    "EQUIVALENCE_DEMONTREE": "égalité prouvée dans le modèle arithmétique natif", "MEME_COMPORTEMENT_OBSERVE": "mêmes résultats sur tous les cas fournis ; au-delà, rien n'est démontré",
    "TEXTE_IDENTIQUE_DEPENDANCE_DIFFERENTE": "même texte, mais ce qu'il appelle diffère", "CONTRADICTION": "même nom, même signature, résultats différents sur un cas", "SIGNATURE_DIFFERENTE": "même nom, contrat d'appel différent",
    "CONTRAT_DIFFERENT": "même nom, même signature, refus ou contrôles différents", "INCONNUE": "aucune preuve dans un sens ni dans l'autre"}
SURES = ("EMPREINTE_IDENTIQUE", "STRUCTURE_IDENTIQUE", "EQUIVALENCE_DEMONTREE")
PLAFOND_FICHIERS, PLAFOND_OCTETS = 60, 300_000


class DemandeRefusee(ValueError):
    pass


def _h(v) -> str:
    return hashlib.sha256((v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)).encode()).hexdigest()


# ───────────── contrat ─────────────
def contrat(c: dict) -> dict:
    """Contrôle de la demande : ce qui manque est nommé."""
    if set(c) - CHAMPS:
        raise DemandeRefusee("CHAMP_INCONNU:" + ",".join(sorted(set(c) - CHAMPS)))
    ss = c.get("sources") or []
    if len(ss) < 2:
        raise DemandeRefusee("DEUX_SOURCES_AU_MOINS")
    vus, n, o = set(), 0, 0
    for s in ss:
        if set(s) - {"ref", "version", "perimetre", "fichiers", "preuves", "remplace", "acquisitions"} or not s.get("ref") or not s.get("version") or not isinstance(s.get("fichiers"), dict) or not s["fichiers"]:
            raise DemandeRefusee(f"SOURCE_INCOMPLETE:{s.get('ref')}")
        k = f"{s['ref']}@{s['version']}"
        if k in vus or not re.fullmatch(r"[A-Za-z0-9_.:-]+@[A-Za-z0-9_.:-]+", k):
            raise DemandeRefusee("SOURCE_EN_DOUBLE_OU_MAL_NOMMEE:" + k)
        vus.add(k)
        n, o = n + len(s["fichiers"]), o + sum(len(t.encode()) for t in s["fichiers"].values())
    if n > PLAFOND_FICHIERS or o > PLAFOND_OCTETS:
        raise DemandeRefusee(f"CORPUS_TROP_GRAND:{n} fichiers, {o} octets")
    for s in ss:
        if s.get("remplace") and s["remplace"] not in vus:
            raise DemandeRefusee("VERSION_PRECEDENTE_ABSENTE:" + s["remplace"])
    if not c.get("conditions_de_qualification") or not c.get("conditions_d_arret"):
        raise DemandeRefusee("CONDITIONS_DE_QUALIFICATION_ET_D_ARRET_REQUISES")
    return {"sources": sorted(vus), "fichiers": n, "octets": o, "proteger": sorted(c.get("proteger") or []), "autorise_une_modification": False}


# ───────────── inventorier ─────────────
class _Anonyme(ast.NodeTransformer):
    """Renomme paramètres et variables locales dans l'ordre d'apparition ; retire la documentation. Les noms libres (dépendances) restent."""

    def __init__(self, f):
        self.noms = {}
        for n in ast.walk(f):
            x = n.arg if isinstance(n, ast.arg) else n.id if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) else None
            if x:
                self.noms.setdefault(x, f"v{len(self.noms)}")

    def visit_Name(self, n):
        return ast.copy_location(ast.Name(self.noms.get(n.id, n.id), n.ctx), n)

    def visit_arg(self, n):
        self.generic_visit(n)
        n.arg = self.noms.get(n.arg, n.arg)
        return n


def _structure(f: ast.AST) -> str:
    g = copy.deepcopy(f)
    if isinstance(g, (ast.FunctionDef, ast.AsyncFunctionDef)):
        if ast.get_docstring(g) is not None:
            g.body = g.body[1:] or [ast.Pass()]
        nested = any(isinstance(x, (ast.FunctionDef, ast.Lambda, ast.Global, ast.Nonlocal)) for x in ast.walk(g) if x is not g)
        if not nested and not any(k.arg for c in ast.walk(g) if isinstance(c, ast.Call) for k in c.keywords if isinstance(c.func, ast.Name) and c.func.id == g.name):
            g = _Anonyme(g).visit(g)
        g.name = "f"
    return _h(ast.dump(g))


def _refus(f: ast.AST) -> list[str]:
    """Contrôles visibles : ce qui est refusé (raise, assert) et sous quelle condition immédiate."""
    out = []
    for n in ast.walk(f):
        if isinstance(n, ast.If) and any(isinstance(x, ast.Raise) for x in n.body):
            out.append("refus si " + ast.unparse(n.test))
        elif isinstance(n, ast.Assert):
            out.append("exige " + ast.unparse(n.test))
    return sorted(out)


def _libres(n: ast.AST) -> set[str]:
    lies = {x.arg for x in ast.walk(n) if isinstance(x, ast.arg)} | {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    lies |= {x.name for x in ast.walk(n) if isinstance(x, (ast.ExceptHandler, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.MatchAs, ast.MatchStar)) and x.name}
    lies |= {a.asname or a.name.split(".")[0] for x in ast.walk(n) if isinstance(x, (ast.Import, ast.ImportFrom)) for a in x.names}
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)} - lies


def inventorier(c: dict) -> dict:
    """Chaque unité de premier niveau : empreinte, signature, structure, contrôles, dépendances (résolues, importées, absentes), preuves fournies."""
    import builtins
    resume, unites, illisibles = contrat(c), {}, []
    for s in c["sources"]:
        k = f"{s['ref']}@{s['version']}"
        defs, imports, arbres = {}, {}, {}
        for chemin, texte in sorted(s["fichiers"].items()):
            try:
                arbres[chemin] = ast.parse(texte)
            except SyntaxError as exc:
                illisibles.append({"source": k, "fichier": chemin, "motif": f"ligne {exc.lineno}"})
                continue
            for n in arbres[chemin].body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defs.setdefault(chemin, {})[n.name] = n
                elif isinstance(n, (ast.Assign, ast.AnnAssign)):
                    for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                        for x in ast.walk(t):
                            if isinstance(x, ast.Name):
                                defs.setdefault(chemin, {})[x.id] = n
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    for a in n.names:
                        imports.setdefault(chemin, {})[a.asname or a.name.split(".")[0]] = ast.unparse(ast.Import([a]) if isinstance(n, ast.Import) else ast.ImportFrom(n.module, [a], n.level))
        modules = {f.rsplit("/", 1)[-1].removesuffix(".py"): f for f in arbres}
        for chemin, ds in defs.items():
            for nom, n in ds.items():
                dep, imp, absentes = [], [], []
                for x in sorted(_libres(n) - {nom} - set(dir(builtins))):
                    if x in ds:
                        dep.append(f"{k}:{chemin}:{x}")
                    elif x in imports.get(chemin, {}):
                        t = imports[chemin][x]
                        m = re.match(r"from \.?([\w.]*) import (\w+)", t)
                        if m and m.group(1).split(".")[-1] in modules:
                            f = modules[m.group(1).split(".")[-1]]
                            (dep if m.group(2) in defs.get(f, {}) else absentes).append(f"{k}:{f}:{m.group(2)}" if m.group(2) in defs.get(f, {}) else m.group(2))
                        else:
                            imp.append(t)
                    else:
                        absentes.append(x)
                fn = isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                unites[f"{k}:{chemin}:{nom}"] = {"source": k, "fichier": chemin, "nom": nom, "genre": "FONCTION" if fn else "CLASSE" if isinstance(n, ast.ClassDef) else "VALEUR", "empreinte": _h(ast.dump(n)), "structure": _structure(n), "signature": ast.unparse(n.args) if fn else None, "arite": len(n.args.args) if fn else None,
                                                 "refus": _refus(n), "documentation": ast.get_docstring(n) if fn or isinstance(n, ast.ClassDef) else None, "dependances": dep, "imports": sorted(imp), "absentes": absentes, "texte": ast.unparse(n), "ligne": n.lineno,
                                                 "preuves": [p for p in s.get("preuves") or [] if p.get("fonction") == nom]}
    memo: dict[str, str] = {}

    def fermee(i, vus=()):                                                    # empreinte de l'unité ET de tout ce qu'elle emploie
        if i in vus:
            return "cycle:" + unites[i]["nom"]
        if i not in memo:
            u = unites[i]
            memo[i] = _h([u["empreinte"], [[unites[d]["nom"], fermee(d, (*vus, i))] for d in u["dependances"]], u["imports"], u["absentes"]])
        return memo[i]
    for i, u in unites.items():
        u["empreinte_fermee"] = fermee(i)
        u["dependances_fermees"] = _h([[[unites[d]["nom"], fermee(d, (i,))] for d in u["dependances"]], u["imports"], u["absentes"]])
    return {"etape": "INVENTORIER", "contrat": resume, "unites": unites, "illisibles": illisibles, "bilan": {"unites": len(unites), "fonctions": sum(u["genre"] == "FONCTION" for u in unites.values()), "sans_preuve": sum(not u["preuves"] for u in unites.values()), "dependances_absentes": sum(bool(u["absentes"]) for u in unites.values())}}


# ───────────── classer ─────────────
def classer(inv: dict) -> dict:
    """Paires candidates entre sources différentes : même nom, même structure, ou même arité dans le fragment arithmétique. Chaque paire reçoit la relation la plus forte PROUVÉE."""
    us = inv["unites"]
    fam: dict[tuple, list] = {}
    for i, u in us.items():
        fam.setdefault(("nom", u["nom"]), []).append(i)
        if u["genre"] == "FONCTION":
            fam.setdefault(("structure", u["structure"]), []).append(i)
    ir = {}
    for i, u in us.items():
        if u["genre"] == "FONCTION" and not u["dependances"] and not u["imports"] and not u["absentes"]:
            try:
                ir[i] = U.expression_depuis_fonction(ast.parse(u["texte"]).body[0])
                fam.setdefault(("arithmetique", u["arite"]), []).append(i)
            except U.ReunificationError:
                pass
    paires = {tuple(sorted((a, b))) for ids in fam.values() for n, a in enumerate(ids) for b in ids[n + 1:] if us[a]["source"] != us[b]["source"]}
    out = []
    for a, b in sorted(paires):
        x, y = us[a], us[b]
        meme = x["nom"] == y["nom"]
        if x["empreinte_fermee"] == y["empreinte_fermee"] and meme:
            r, p = "EMPREINTE_IDENTIQUE", x["empreinte_fermee"]
        elif x["genre"] == y["genre"] == "FONCTION" and x["structure"] == y["structure"] and x["dependances_fermees"] == y["dependances_fermees"]:
            r, p = "STRUCTURE_IDENTIQUE", x["structure"]
        elif x["structure"] == y["structure"]:
            r, p = "TEXTE_IDENTIQUE_DEPENDANCE_DIFFERENTE", x["structure"]
        else:
            r, p = None, None
            if a in ir and b in ir and x["arite"] == y["arite"]:
                e = U.equivalence(ir[a], _aligner(ir[a], ir[b], x, y), {"math": "int"})
                if e["verdict"] == "EQUIVALENCE_PROUVEE_DANS_LE_MODELE":
                    r, p = "EQUIVALENCE_DEMONTREE", _h(e["moteur"])
                elif e["verdict"] == "CONTRE_EXEMPLE" and meme:
                    r, p = "CONTRADICTION", _h(e["moteur"])
            if r is None and meme:
                r = "SIGNATURE_DIFFERENTE" if x["signature"] != y["signature"] else "CONTRAT_DIFFERENT" if x["refus"] != y["refus"] else "INCONNUE"
        if r:
            out.append({"a": a, "b": b, "relation": r, "preuve": p, "meme_nom": meme})
    lies = {i for p in out for i in (p["a"], p["b"])}
    return {"etape": "CLASSER", "relations": out, "propres_a_une_source": sorted(set(us) - lies), "bilan": {r: n for r in RELATIONS if (n := sum(x["relation"] == r for x in out))}, "examinees": len(paires)}


def _aligner(ea: dict, eb: dict, x: dict, y: dict) -> dict:
    """Même position, même variable : (a, b) et (x, y) se comparent par rang de paramètre."""
    pa, pb = ([a.arg for a in ast.parse(u["texte"]).body[0].args.args] for u in (x, y))
    m = dict(zip(pb, pa))

    def go(v):
        if isinstance(v, dict):
            return {k: (m.get(z, z) if k == "name" and v.get("kind") == "variable" else go(z)) for k, z in v.items()}
        return [go(z) for z in v] if isinstance(v, list) else v
    return go(eb)


# ───────────── comparer : comportement observé, confiné ─────────────
def _module(inv: dict, i: str) -> str:
    """L'unité et ce qu'elle emploie, dans l'ordre ; rien d'autre."""
    us, ordre, imps = inv["unites"], [], []

    def aller(j):
        if j in ordre:
            return
        for d in us[j]["dependances"]:
            if d != i and d not in pile:
                pile.append(d)
                aller(d)
        ordre.append(j)
        imps.extend(us[j]["imports"])
    pile = [i]
    aller(i)
    return "\n".join([*sorted(set(imps)), *dict.fromkeys(us[j]["texte"] for j in ordre)]) + "\n"


def comparer(inv: dict, cla: dict, cas: dict) -> dict:
    """Pour chaque paire non sûre de même nom : les cas fournis, joués sur les deux versions dans le bac à sable natif. Sans cas : reste INCONNUE."""
    from concurrent.futures import ThreadPoolExecutor

    import obsidia_p1_engineering_projects_v1 as EP
    us, rel = inv["unites"], [dict(r) for r in cla["relations"]]
    aj = [r for r in rel if r["relation"] not in SURES and r["meme_nom"] and us[r["a"]]["genre"] == "FONCTION" == us[r["b"]]["genre"] and cas.get(us[r["a"]]["nom"])]
    a_jouer = sorted({i for r in aj for i in (r["a"], r["b"]) if not us[i]["absentes"]})

    def jouer(i):
        r = N._muet(EP.run_sandbox_tests, _module(inv, i), cas[us[i]["nom"]])
        if r["status"] not in ("ALL_PASS", "FAILED") or r.get("load_error"):
            return i, None
        return i, {x["name"]: ("CONFORME", None) if x["status"] == "PASS" else ("ECART", re.sub(r"0x[0-9a-f]+", "", x["detail"].split(" OBTENU ")[-1])[:200]) for x in r["results"]}
    with ThreadPoolExecutor(3) as ex:
        obs = dict(ex.map(jouer, a_jouer))
    for r in aj:
        x, y = obs.get(r["a"]), obs.get(r["b"])
        if x is None or y is None:
            r["observation"] = "NON_JOUABLE"
            continue
        diff = sorted(k for k in x if x[k] != y.get(k))
        r["observation"] = {"cas": len(x), "differents": diff, "conformes": [sum(v[0] == "CONFORME" for v in z.values()) for z in (x, y)]}
        if diff:
            r["relation"], r["relation_avant"] = "CONTRADICTION", r["relation"]
        elif r["relation"] in ("INCONNUE", "TEXTE_IDENTIQUE_DEPENDANCE_DIFFERENTE"):
            r["relation"], r["relation_avant"] = "MEME_COMPORTEMENT_OBSERVE", r["relation"]
        # signature ou contrôles différents : des résultats égaux sur les cas n'effacent pas la différence de contrat
    return {"etape": "COMPARER", "relations": rel, "observees": {i: {k: v[0] for k, v in o.items()} if o else None for i, o in obs.items()}, "bilan": {r: n for r in RELATIONS if (n := sum(x["relation"] == r for x in rel))}}


# ───────────── proposer ─────────────
def proposer(inv: dict, comp: dict, c: dict) -> dict:
    """Une ligne par nom et par groupe sûr. Rien n'est supprimé : une unité est gardée, représentée par une identique, gardée en variante, ou rendue à une personne."""
    us, parent = inv["unites"], {}
    remplace = {f"{s['ref']}@{s['version']}": s["remplace"] for s in c["sources"] if s.get("remplace")}

    def tete(i):
        while parent.get(i, i) != i:
            i = parent[i]
        return i
    for r in comp["relations"]:
        if r["relation"] in SURES:
            a, b = tete(r["a"]), tete(r["b"])
            if a != b:
                parent[max(a, b)] = min(a, b)
    groupes: dict[str, list] = {}
    for i in us:
        groupes.setdefault(tete(i), []).append(i)
    rel = {}
    for r in comp["relations"]:
        if tete(r["a"]) != tete(r["b"]):
            rel.setdefault(frozenset((tete(r["a"]), tete(r["b"]))), []).append(r)
    connues = {d["nom"]: d for d in c.get("divergences_connues") or []}
    lignes, questions = {}, []
    for t, ids in sorted(groupes.items()):
        u, autres = us[t], [(next(iter(k - {t})), rs) for k, rs in rel.items() if t in k]
        homonymes = [(g, rs) for g, rs in autres if us[g]["nom"] == u["nom"] or any(r["meme_nom"] for r in rs)]
        absentes = sorted({x for i in ids for x in us[i]["absentes"]})
        base = {"representant": t, "membres": ids, "noms": sorted({us[i]["nom"] for i in ids}), "sources": sorted({us[i]["source"] for i in ids}), "preuves": sum(len(us[i]["preuves"]) for i in ids), "relations": [{"avec": g, "relation": r["relation"]} for g, rs in homonymes for r in rs]}
        rs = {r["relation"] for _, x in homonymes for r in x}
        succ = [g for g, _ in homonymes if any(remplace.get(us[g2]["source"]) in {us[i]["source"] for i in ids} for g2 in groupes[g])]
        if absentes:
            d, m = "DEPENDANCE_A_RESOUDRE", "dépendances absentes : " + ", ".join(absentes)
        elif not homonymes:
            d, m = ("REPRESENTER" if len(ids) > 1 else "CONSERVER"), "définitions équivalentes, une seule sert ; provenances gardées" if len(ids) > 1 else "acquisition propre à une source"
        elif u["nom"] in connues:
            d, m = "VARIANTE_CONSERVEE", "divergence déjà reconnue : " + str(connues[u["nom"]].get("motif"))
        elif rs <= {"MEME_COMPORTEMENT_OBSERVE"}:
            d, m = "A_DECIDER", "même comportement sur les cas fournis seulement ; l'équivalence n'est pas démontrée"
        elif succ:
            d, m = "A_DECIDER", "une version plus récente existe et diffère : remplacer demande une autorisation"
        else:
            d, m = "A_DECIDER", "divergence : " + ", ".join(sorted(rs))
        lignes[t] = {**base, "decision_proposee": d, "motif": m}
        if d == "A_DECIDER":
            questions.append({"nom": u["nom"], "unite": t, "options": ["CONSERVER_LES_VARIANTES", *(f"RETENIR:{x}" for x in sorted([t, *(g for g, _ in homonymes)]))], "motif": m})
    par_nom: dict[str, dict] = {}
    for q in questions:
        x = par_nom.setdefault(q["nom"], {"nom": q["nom"], "options": [], "motifs": []})
        x["options"] = sorted({*x["options"], *q["options"]})
        x["motifs"] = sorted({*x["motifs"], q["motif"]})
    prot = set(c.get("proteger") or [])
    return {"etape": "PROPOSER", "groupes": lignes, "decisions_humaines": list(par_nom.values()), "garanties_affectees": sorted({x for t, l in lignes.items() if l["decision_proposee"] != "CONSERVER" for i in l["membres"] for x in us[i]["refus"]}), "fonctions_protegees_absentes": sorted(prot - {u["nom"] for u in us.values()}),
            "essais_necessaires": sorted({us[t]["nom"] for t in lignes if us[t]["genre"] == "FONCTION" and us[t]["nom"] not in (c.get("cas") or {})}), "bilan": {d: sum(l["decision_proposee"] == d for l in lignes.values()) for d in ("CONSERVER", "REPRESENTER", "VARIANTE_CONSERVEE", "A_DECIDER", "DEPENDANCE_A_RESOUDRE")}, "applique": False}


# ───────────── composer en laboratoire ─────────────
def composer(inv: dict, prop: dict, decisions: dict | None = None) -> dict:
    """Un module candidat. `decisions` : {nom: option} choisies par une personne ; sans décision, les variantes sont TOUTES gardées sous un nom qui dit leur source."""
    us, decisions = inv["unites"], decisions or {}
    for d in prop["decisions_humaines"]:
        if d["nom"] in decisions and decisions[d["nom"]] not in d["options"]:
            raise DemandeRefusee(f"DECISION_HORS_OPTIONS:{d['nom']}")
    if x := set(decisions) - {d["nom"] for d in prop["decisions_humaines"]}:
        raise DemandeRefusee("DECISION_SANS_QUESTION:" + ",".join(sorted(x)))
    vers, garde, ecartees = {}, [], []
    noms: dict[str, list] = {}
    for t, l in prop["groupes"].items():
        if l["decision_proposee"] == "DEPENDANCE_A_RESOUDRE":
            ecartees.append({"unite": t, "motif": l["motif"]})
            continue
        ch = decisions.get(us[t]["nom"], "")
        if ch.startswith("RETENIR:") and ch[8:] != t and l["decision_proposee"] == "A_DECIDER":
            ecartees.append({"unite": t, "motif": "décision humaine : " + ch})
            for i in l["membres"]:
                vers[i] = ch[8:]
            continue
        garde.append(t)
        noms.setdefault(us[t]["nom"], []).append(t)
        for i in l["membres"]:
            vers[i] = t
    perdues = {x["unite"] for x in ecartees if "dépendances" in x["motif"]}
    while p := [t for t in garde if any(vers.get(d, d) in perdues or d in perdues or vers.get(d) is None for d in us[t]["dependances"])]:       # ce qui s'appuie sur une unité inutilisable l'est aussi
        for t in p:
            garde.remove(t)
            perdues.add(t)
            noms[us[t]["nom"]].remove(t)
            ecartees.append({"unite": t, "motif": "s'appuie sur une unité dont une dépendance est absente"})
    final = {}
    for nom, ts in noms.items():
        for t in ts:
            final[t] = nom if len(ts) == 1 else nom + "__" + re.sub(r"\W", "_", us[t]["source"])
    if len(set(final.values())) != len(final):                                 # même nom, même source, deux fichiers
        for t in final:
            if list(final.values()).count(final[t]) > 1:
                final[t] += "_" + _h(t)[:6]
    ordre, morceaux, prov = [], [], []

    def aller(t, pile=()):
        if t in ordre or t in pile:
            return
        for d in us[t]["dependances"]:
            aller(vers[d], (*pile, t))
        ordre.append(t)
    for t in sorted(garde, key=lambda x: (us[x]["genre"] == "FONCTION", x)):
        aller(t)
    faits = set()
    for t in ordre:
        u = us[t]
        ren = {us[d]["nom"]: final[vers[d]] for d in u["dependances"]} | {u["nom"]: final[t]}
        a = ast.parse(u["texte"])
        for n in ast.walk(a):
            if isinstance(n, ast.Name) and n.id in ren:
                n.id = ren[n.id]
        if u["genre"] != "VALEUR":
            a.body[0].name = final[t]
        texte = ast.unparse(a)
        if texte not in faits:
            faits.add(texte)
            morceaux.append(texte)
        prov.append({"nom_compose": final[t], "unite": t, "represente": prop["groupes"][t]["membres"], "empreinte_source": u["empreinte"], "renomme": final[t] != u["nom"] or any(k != v for k, v in ren.items())})
    imps = sorted({i for t in ordre for i in us[t]["imports"]})
    src = "\n".join(imps) + ("\n\n\n" if imps else "") + "\n\n\n".join(morceaux) + "\n"
    ast.parse(src)
    return {"etape": "COMPOSER", "source": src, "source_sha256": _h(src), "provenance": prov, "ecartees": ecartees, "decisions": decisions, "noms": {i: final.get(vers.get(i)) for i in us}, "applique": False}


# ───────────── qualifier ─────────────
def qualifier(inv: dict, prop: dict, comp: dict, c: dict) -> dict:
    """Chaque version d'origine garde-t-elle son comportement dans le composé ? Cas d'ORIGINE joués sur l'origine puis sur le nom composé ; fragment non renommé relu à l'octet."""
    import obsidia_p1_engineering_projects_v1 as EP
    us, cas = inv["unites"], c.get("cas") or {}
    arbre = {n.name if hasattr(n, "name") else ast.unparse(n): n for n in ast.parse(comp["source"]).body}
    alteres = [p["unite"] for p in comp["provenance"] if not p["renomme"] and us[p["unite"]]["genre"] != "VALEUR" and _h(ast.dump(arbre[p["nom_compose"]])) != p["empreinte_source"]]
    joues, attendus = [], {}
    from concurrent.futures import ThreadPoolExecutor
    cibles = [i for i, u in us.items() if u["genre"] == "FONCTION" and cas.get(u["nom"]) and comp["noms"].get(i) and not u["absentes"]]

    def origine(i):
        r = N._muet(EP.run_sandbox_tests, _module(inv, i), cas[us[i]["nom"]])
        return i, {x["name"]: (x["status"], re.sub(r"0x[0-9a-f]+", "", x["detail"].split(" OBTENU ")[-1])[:200] if x["status"] != "PASS" else None) for x in r.get("results", [])}
    with ThreadPoolExecutor(3) as ex:
        attendus = dict(ex.map(origine, cibles))
    for i in cibles:
        for x in cas[us[i]["nom"]]:
            e = ast.parse(x["expression"], mode="eval")
            for n in ast.walk(e):
                if isinstance(n, ast.Name) and n.id == us[i]["nom"]:
                    n.id = comp["noms"][i]
            joues.append({"nom": f"{i}|{x['nom']}", "expression": ast.unparse(e), "attendu": x["attendu"]})
    uniques = {x["expression"]: x for x in joues}
    r = N._muet(EP.run_sandbox_tests, comp["source"], [{**x, "nom": k} for k, x in uniques.items()]) if joues else {"status": "ALL_PASS", "results": []}
    obt = {x["name"]: (x["status"], re.sub(r"0x[0-9a-f]+", "", x["detail"].split(" OBTENU ")[-1])[:200] if x["status"] != "PASS" else None) for x in r.get("results", [])}
    choisies = {n for n, o in comp["decisions"].items() if o.startswith("RETENIR:")}
    ecarts = [x["nom"] for x in joues if obt.get(x["expression"]) != attendus[x["nom"].split("|")[0]].get(x["nom"].split("|")[1])]
    voulus = [x for x in ecarts if us[x.split("|")[0]]["nom"] in choisies]
    presents = {p["unite"] for p in comp["provenance"]}
    protegees = sorted(set(c.get("proteger") or []) - {us[i]["nom"] for p in comp["provenance"] for i in p["represente"]})
    sans_cas = sorted({us[t]["nom"] for t in presents if us[t]["genre"] == "FONCTION"} - set(cas))
    ouvertes = sorted(d["nom"] for d in prop["decisions_humaines"] if d["nom"] not in comp["decisions"])
    refus = [*("FRAGMENT_ALTERE:" + x for x in alteres), *("COMPORTEMENT_CHANGE:" + x for x in ecarts if x not in voulus), *("FONCTION_PROTEGEE_ABSENTE:" + x for x in protegees), *([] if r["status"] in ("ALL_PASS", "FAILED") and not r.get("load_error") else ["MODULE_NON_CHARGE:" + str(r.get("load_error"))[:100]])]
    return {"etape": "QUALIFIER", "verdict": "REFUSEE" if refus else "QUALIFIEE_EN_LABORATOIRE", "refus": refus, "cas_joues": len(joues), "ecarts_voulus_par_decision": voulus, "fonctions_sans_cas": sans_cas, "divergences_ouvertes": ouvertes, "autorise": False, "limite": "qualifiée sur les cas fournis et l'identité des fragments ; aucune équivalence générale"}


def presenter(inv, cla, prop, comp, qual, c) -> dict:
    """Dossier pour la gouvernance. Ce n'est pas une autorisation d'appliquer."""
    return {"etape": "PRESENTER", "objet": inv["contrat"]["sources"], "inventaire": inv["bilan"], "correspondances": cla["bilan"], "propositions": prop["bilan"], "decisions_attendues": [d for d in prop["decisions_humaines"] if d["nom"] not in comp["decisions"]], "decisions_prises": comp["decisions"], "ecartees": comp["ecartees"], "illisibles": inv["illisibles"],
            "candidat_sha256": comp["source_sha256"], "qualification": qual["verdict"], "refus": qual["refus"], "fonctions_sans_cas": qual["fonctions_sans_cas"], "contraintes": c.get("contraintes") or [], "conditions_d_arret": c["conditions_d_arret"], "modification_autorisee": False, "decision_authority": "KX108_ONLY"}


# ───────────── fonctions de workflow et mission ─────────────
def etape(e: dict, ctx: dict) -> dict:
    """Fonction native `reunification.etape` : {"etape", "contrat", …résultats précédents}. L'inventaire n'est pas refait à la reprise : il vient de l'étape conservée."""
    n, c = e.get("etape"), e.get("contrat") or {}
    try:
        r = (inventorier(c) if n == "INVENTORIER" else classer(e["inventaire"]) if n == "CLASSER" else comparer(e["inventaire"], e["classement"], c.get("cas") or {}) if n == "COMPARER" else proposer(e["inventaire"], e["comparaison"], c) if n == "PROPOSER"
             else composer(e["inventaire"], e["proposition"], e.get("decisions")) if n == "COMPOSER" else qualifier(e["inventaire"], e["proposition"], e["composition"], c) if n == "QUALIFIER" else presenter(e["inventaire"], e["comparaison"], e["proposition"], e["composition"], e["qualification"], c) if n == "PRESENTER" else None)
    except DemandeRefusee as exc:
        return {"conforme": False, "raisons": [str(exc)], "sortie": None}
    if r is None:
        raise ValueError("ETAPE_DE_REUNIFICATION_INCONNUE")
    ok = r.get("verdict") != "REFUSEE"
    return {"conforme": ok, "raisons": r.get("refus", []) if not ok else [], "sortie": r}


def mission(c: dict, decisions: dict | None = None) -> dict:
    """Workflow persistant. Divergences ouvertes : la composition attend une approbation humaine ; les décisions entrent par `mission.modifier`, sans refaire l'inventaire."""
    contrat(c)
    d = lambda x: {"$de": x}  # noqa: E731
    leger = {k: v for k, v in c.items() if k != "sources"} | {"sources": [{k: v for k, v in s.items() if k != "fichiers"} for s in c["sources"]]}
    f = lambda i, e, dep, **x: {"id": i.lower(), "fonction": "reunification.etape", "entree": {"etape": i, **e}, "depend_de": dep, **x}  # noqa: E731
    return {"etapes": [f("INVENTORIER", {"contrat": c}, []), f("CLASSER", {"inventaire": d("inventorier")}, ["inventorier"]), f("COMPARER", {"inventaire": d("inventorier"), "classement": d("classer"), "contrat": leger}, ["inventorier", "classer"]),
                       f("PROPOSER", {"inventaire": d("inventorier"), "comparaison": d("comparer"), "contrat": leger}, ["inventorier", "comparer"]),
                       f("COMPOSER", {"inventaire": d("inventorier"), "proposition": d("proposer"), **({"decisions": decisions} if decisions else {})}, ["inventorier", "proposer"], approbation=True),
                       f("QUALIFIER", {"inventaire": d("inventorier"), "proposition": d("proposer"), "composition": d("composer"), "contrat": leger}, ["inventorier", "proposer", "composer"]),
                       f("PRESENTER", {"inventaire": d("inventorier"), "comparaison": d("comparer"), "proposition": d("proposer"), "composition": d("composer"), "qualification": d("qualifier"), "contrat": leger}, ["inventorier", "comparer", "proposer", "composer", "qualifier"])]}


def derouler(c: dict, decisions: dict | None = None) -> dict:
    """Toute la chaîne, sans persistance : pour mesurer."""
    inv = inventorier(c)
    cla = classer(inv)
    cmp_ = comparer(inv, cla, c.get("cas") or {})
    prop = proposer(inv, cmp_, c)
    comp = composer(inv, prop, decisions)
    qual = qualifier(inv, prop, comp, c)
    return {"inventaire": inv, "classement": cla, "comparaison": cmp_, "proposition": prop, "composition": comp, "qualification": qual, "dossier": presenter(inv, cmp_, prop, comp, qual, c)}
