"""P1-FUNCTIONAL-03 : OPTIMISER une organisation sur ses propres données, dans n'importe lequel des quatorze domaines.

Une seule chaîne : OBSERVATION → DIAGNOSTIC → CONTRAINTES → PROPOSITIONS → COMPARAISON → QUALIFICATION → MESURE → RESTITUTION. Le domaine n'apporte qu'un contrat :
des tables, des indicateurs (requêtes de lecture, contrôlées par l'adaptateur SQL natif), des contraintes, des colonnes protégées et des leviers. P1 cherche lui-même les
propositions concurrentes. Trois natures de gain ne se mélangent pas : DEMONTRE (exécution réelle), SIMULE (calcul sur les données fournies), ESTIME (le calcul lit une hypothèse).
Aucun classement universel, aucune allocation, aucune décision : KX108 seule autorité.
"""
from __future__ import annotations

import copy
import functools
import itertools
import sqlite3

import obsidia_p1_business_domains_v1 as MD
import obsidia_p1_native_organs_v1 as N

DOMAINES = ("organisationnel", "operationnel", "commercial", "marketing", "financier", "humain", "logistique", "informatique", "cognitif", "algorithmique", "energetique", "environnemental", "strategique", "qualite")
ETAPES = ("OBSERVATION", "DIAGNOSTIC", "CONTRAINTES", "PROPOSITIONS", "COMPARAISON", "QUALIFICATION", "MESURE", "RESTITUTION")
CHAMPS = {"domaine", "objectif", "tables", "observees", "hypotheses", "indicateurs", "contraintes", "proteges", "leviers", "propositions", "controle", "preferences"}
EXHAUSTIF, MONTREES = 4096, 6


class OptimisationRefusee(ValueError):
    pass


# ───────────── contrat ─────────────
def verifier(c: dict) -> dict:
    if x := sorted(set(c) - CHAMPS):
        raise OptimisationRefusee("CHAMP_INCONNU:" + ",".join(x))
    if x := [k for k in ("domaine", "objectif", "tables", "indicateurs", "leviers") if not c.get(k)]:
        raise OptimisationRefusee("CONTRAT_INCOMPLET:" + ",".join(x))
    if c["domaine"] not in DOMAINES:
        raise OptimisationRefusee(f"DOMAINE_NON_COUVERT:{c['domaine']} (couverts : {', '.join(DOMAINES)})")
    for n, i in c["indicateurs"].items():
        if set(i) - {"requete", "sens", "unite"} or i.get("sens") not in ("min", "max") or not i.get("requete"):
            raise OptimisationRefusee("INDICATEUR_ILLISIBLE:" + n)
    for k in c.get("contraintes") or []:
        if set(k) - {"id", "indicateur", "regle", "attendu"} or k.get("indicateur") not in c["indicateurs"] or k.get("regle") not in MD.REGLES or not k.get("id"):
            raise OptimisationRefusee(f"CONTRAINTE_ILLISIBLE:{k.get('id')}")
    vus, ids = set(), set()
    for l in c["leviers"]:
        t = c["tables"].get(l.get("table")) or []
        if set(l) - {"id", "table", "ou", "colonne", "valeurs"} or not l.get("id") or l["id"] in ids or not l.get("valeurs") or not t or l["colonne"] not in t[0]:
            raise OptimisationRefusee(f"LEVIER_ILLISIBLE:{l.get('id')}")
        ids.add(l["id"])
        if f"{l['table']}.{l['colonne']}" in (c.get("proteges") or []):
            raise OptimisationRefusee(f"LEVIER_SUR_UNE_DONNEE_PROTEGEE:{l['id']}:{l['table']}.{l['colonne']}")
        r = _rangs(t, l)
        if not r:
            raise OptimisationRefusee("LEVIER_SANS_LIGNE:" + l["id"])
        if len({repr(t[i][l["colonne"]]) for i in r}) > 1:
            raise OptimisationRefusee("LEVIER_SUR_DES_VALEURS_DIFFERENTES:" + l["id"])        # sinon « ne rien changer » ne serait plus un choix exprimable
        if vus & (z := {(l["table"], l["colonne"], i) for i in r}):
            raise OptimisationRefusee("LEVIERS_QUI_SE_CHEVAUCHENT:" + l["id"])
        vus |= z
    for n, p in (c.get("propositions") or {}).items():
        if x := sorted(set(p) - ids):
            raise OptimisationRefusee(f"PROPOSITION_HORS_LEVIERS:{n}:{','.join(x)}")
    if x := [p for p in c.get("preferences") or [] if set(p) - {"indicateur", "au_plus", "au_moins"} or p.get("indicateur") not in c["indicateurs"]]:
        raise OptimisationRefusee(f"PREFERENCE_ILLISIBLE:{x[0]}")
    return c


def _rangs(lignes: list, l: dict) -> list[int]:
    return [i for i, x in enumerate(lignes) if all(x.get(k) == v for k, v in (l.get("ou") or {}).items())]


def _actuel(c: dict, l: dict):
    t = c["tables"][l["table"]]
    return t[_rangs(t, l)[0]][l["colonne"]]


# ───────────── évaluer ─────────────
def _valeur(b, requete: str):
    try:
        r = b.execute(requete).fetchmany(2)
    except sqlite3.Error as exc:
        raise OptimisationRefusee("INDICATEUR_REFUSE:" + str(exc)[:160]) from exc
    if len(r) != 1 or len(r[0]) != 1 or not isinstance(r[0][0], (int, float)):
        raise OptimisationRefusee(f"INDICATEUR_SANS_VALEUR_UNIQUE:{requete[:80]}")
    return MD._net(r[0][0])


@functools.lru_cache(maxsize=512)
def _plan(requete: str, schema: tuple) -> str:
    """Le contrôle natif (1,5 s) ne dépend que de la requête et du schéma : il est fait une fois par couple. L'interdiction d'écrire, elle, est relue à chaque exécution."""
    return MD.plan_sql(requete, list(schema))


def mesurer(tables: dict, indicateurs: dict) -> tuple[dict, dict]:
    """(valeurs, colonnes réellement lues par chaque indicateur)."""
    vals, lues = {}, {}
    with MD.tables_en_memoire(tables) as (b, schema):
        for n, i in indicateurs.items():
            _plan(i["requete"], tuple(schema))
        for n, i in indicateurs.items():
            vu: set = set()
            MD.lecture_seule(b, vu)
            vals[n] = _valeur(b, i["requete"])
            lues[n] = sorted(vu)
    return vals, lues


def appliquer(tables: dict, c: dict, choix: dict) -> dict:
    out = copy.deepcopy(tables)
    for l in c["leviers"]:
        if l["id"] in choix:
            for i in _rangs(tables[l["table"]], l):
                out[l["table"]][i][l["colonne"]] = choix[l["id"]]
    return out


def _ecarts(c: dict, v: dict) -> list[str]:
    return [k["id"] for k in c.get("contraintes") or [] if not MD.REGLES[k["regle"]](v[k["indicateur"]], k["attendu"])]


def _mieux(ind: dict, a: dict, b: dict) -> bool:
    """a domine b : au moins aussi bon partout, meilleur quelque part."""
    s = [(a[n] - b[n]) * (1 if i["sens"] == "max" else -1) for n, i in ind.items()]
    return min(s) >= 0 and max(s) > 0


def explorer(c: dict) -> dict:
    """Toutes les combinaisons quand elles tiennent sous la borne ; sinon, descente depuis l'existant pour chaque indicateur, et la limite est dite."""
    ls, ind = c["leviers"], c["indicateurs"]
    actuel = {l["id"]: _actuel(c, l) for l in ls}
    opts = {l["id"]: [actuel[l["id"]], *(v for v in l["valeurs"] if v != actuel[l["id"]])] for l in ls}
    total = 1
    for o in opts.values():
        total *= len(o)
    vus: dict[tuple, dict] = {}
    with MD.tables_en_memoire(c["tables"]) as (b, _):
        ou = {l["id"]: [i + 1 for i in _rangs(c["tables"][l["table"]], l)] for l in ls}
        par_id = {l["id"]: l for l in ls}
        etat = dict(actuel)

        def poser(cible):
            for k, v in cible.items():
                if etat[k] != v:
                    l = par_id[k]
                    b.executemany(f"UPDATE {l['table']} SET {l['colonne']} = ? WHERE rowid = ?", [(v, r) for r in ou[k]])
                    etat[k] = v

        def evaluer(t):
            if t not in vus:
                poser(dict(zip(opts, t)))
                vus[t] = {n: _valeur(b, i["requete"]) for n, i in ind.items()}
            return vus[t]
        depart = tuple(actuel.values())
        if total <= EXHAUSTIF:
            for t in itertools.product(*opts.values()):
                evaluer(t)
        else:
            cles = list(opts)
            for n, i in ind.items():
                note = lambda t, n=n, s=(1 if i["sens"] == "min" else -1): (len(_ecarts(c, evaluer(t))), s * evaluer(t)[n])  # noqa: E731
                t = depart
                while len(vus) < EXHAUSTIF:
                    m = min(((*t[:j], v, *t[j + 1:]) for j, k in enumerate(cles) for v in opts[k]), key=note)
                    if note(m) >= note(t):
                        break
                    t = m
    return {"combinaisons": total, "explorees": len(vus), "exploration": "COMPLETE" if total <= EXHAUSTIF else "PARTIELLE", "depart": dict(actuel), "cles": list(opts), "evaluees": vus}


# ───────────── étapes ─────────────
def observer(c: dict) -> dict:
    v, lues = mesurer(c["tables"], c["indicateurs"])
    hyp, obs = set(c.get("hypotheses") or []), set(c.get("observees") or [])
    src = {n: "HYPOTHESE" if hyp & set(x) else "OBSERVE" if x and {y.split(".")[0] for y in x} <= obs else "DECLARE" for n, x in lues.items()}
    return {"contrat": c, "contrat_sha256": N._sha(c), "initial": v, "colonnes_lues": lues, "origine": src, "nature_du_calcul": {n: "ESTIME" if s == "HYPOTHESE" else "SIMULE" for n, s in src.items()}, "lignes": {t: len(x) for t, x in c["tables"].items()}}


def diagnostiquer(o: dict) -> dict:
    """Ce qui ne va pas aujourd'hui, et de quel levier chaque indicateur dépend réellement (un levier sans effet mesuré est dit tel)."""
    c, v = o["contrat"], o["initial"]
    effets = {}
    for l in c["leviers"]:
        ici = {}
        for x in l["valeurs"]:
            if x != _actuel(c, l):
                w = mesurer(appliquer(c["tables"], c, {l["id"]: x}), c["indicateurs"])[0]
                for n in v:
                    if w[n] != v[n]:
                        ici.setdefault(n, []).append(MD._net(w[n] - v[n]))
        effets[l["id"]] = {n: [min(d), max(d)] for n, d in ici.items()}
    return {"contrat_sha256": o["contrat_sha256"], "insuffisances": [{"contrainte": k["id"], "indicateur": k["indicateur"], "valeur": v[k["indicateur"]], "regle": k["regle"], "attendu": k["attendu"], "origine": o["origine"][k["indicateur"]]} for k in c.get("contraintes") or [] if k["id"] in _ecarts(c, v)],
            "effets_des_leviers": effets, "leviers_sans_effet": sorted(k for k, x in effets.items() if not x), "inconnues": sorted(n for n, s in o["origine"].items() if s == "HYPOTHESE")}


def contraindre(o: dict) -> dict:
    """Mêmes règles que toute contrainte métier : évaluées par l'organe commun, qui voit aussi deux bornes intenables ensemble."""
    c = o["contrat"]
    if not c.get("contraintes"):
        return {"contrat_sha256": o["contrat_sha256"], "tenables": True, "contradictions": [], "initiales": [], "proteges": c.get("proteges") or []}
    r = MD.contraindre({"contraintes": [{"id": k["id"], "domaine": c["domaine"], "grandeur": k["indicateur"], "valeur": o["initial"][k["indicateur"]], "regle": k["regle"], "attendu": k["attendu"], "unite": c["indicateurs"][k["indicateur"]].get("unite")} for k in c["contraintes"]]}, {})["sortie"]
    return {"contrat_sha256": o["contrat_sha256"], "tenables": not r["contradictoire"], "contradictions": r["contradictoire"], "initiales": r["ecarts"], "proteges": c.get("proteges") or []}


def proposer(o: dict, k: dict) -> dict:
    c, ind = o["contrat"], o["contrat"]["indicateurs"]
    if not k["tenables"]:
        return {"contrat_sha256": o["contrat_sha256"], "propositions": {}, "motif": "CONTRAINTES_INTENABLES_ENSEMBLE", "contradictions": k["contradictions"], "exploration": None}
    x = explorer(c)
    cles, tout = x["cles"], x.pop("evaluees")
    ch = lambda t: {i: v for i, v in zip(cles, t) if v != x["depart"][i]}  # noqa: E731
    ko = {t: _ecarts(c, v) for t, v in tout.items()}
    bons = [t for t in tout if not ko[t] and ch(t)]
    note = lambda n: (lambda t: (*(tout[t][m] * (1 if ind[m]["sens"] == "min" else -1) for m in [n, *(y for y in ind if y != n)]), len(ch(t)), repr(t)))  # noqa: E731
    uniques = {}
    for t in sorted(bons, key=lambda t: (len(ch(t)), repr(t))):                # à résultat égal, la proposition qui change le moins
        uniques.setdefault(tuple(tout[t].values()), t)
    front = [t for v, t in uniques.items() if not any(_mieux(ind, tout[u], tout[t]) for u in uniques.values())]
    choisis: dict = {}
    for n in ind:
        if front:
            choisis.setdefault(min(front, key=note(n)), "meilleure-" + n)
    for t in sorted(front, key=lambda t: (len(ch(t)), repr(t))):
        if len(choisis) < MONTREES:
            choisis.setdefault(t, "equilibre-" + str(len(choisis) + 1))
    fiche = lambda t, orig: {"choix": ch(t), "indicateurs": tout[t], "origine": orig, "ecarts": ko[t]}  # noqa: E731
    out = {nom: fiche(t, "TROUVEE") for t, nom in choisis.items()}
    for n in ind:                                                              # la plus tentante, refusée : elle montre ce que coûtent les contraintes
        t = min(tout, key=note(n))
        if ko[t]:
            out["refusee-" + n] = fiche(t, "TROUVEE")
    for n, p in (c.get("propositions") or {}).items():
        v = mesurer(appliquer(c["tables"], c, p), ind)[0]
        out[n] = {"choix": p, "indicateurs": v, "origine": "FOURNIE", "ecarts": _ecarts(c, v)}
    return {"contrat_sha256": o["contrat_sha256"], "propositions": out, "admissibles": len(bons), "non_dominees_en_tout": len(front), "refus_par_contrainte": {i["id"]: sum(i["id"] in e for e in ko.values()) for i in c.get("contraintes") or []}, "motif": None if bons else "AUCUNE_COMBINAISON_NE_TIENT_LES_CONTRAINTES", **{y: x[y] for y in ("combinaisons", "explorees", "exploration")}}


def comparer(o: dict, p: dict) -> dict:
    import obsidia_product_structural_optimization_v1 as O
    c, ind, v0 = o["contrat"], o["contrat"]["indicateurs"], o["initial"]
    lignes, cs = {}, []
    for n, x in p["propositions"].items():
        d = {}
        for i, s in ind.items():
            e = MD._net(x["indicateurs"][i] - v0[i])
            d[i] = {"avant": v0[i], "apres": x["indicateurs"][i], "ecart": e, "effet": "IDENTIQUE" if e == 0 else "AMELIORE" if (e < 0) == (s["sens"] == "min") else "DEGRADE", "nature": o["nature_du_calcul"][i], "unite": s.get("unite")}
        lignes[n] = {"origine": x["origine"], "choix": x["choix"], "effets": d, "refus": x["ecarts"], "ameliore": sorted(i for i, y in d.items() if y["effet"] == "AMELIORE"), "degrade": sorted(i for i, y in d.items() if y["effet"] == "DEGRADE")}
        cs.append(O.make_candidate(candidate_id="opt-" + n, objective=c["objectif"], baseline={"metrics": v0}, transformation={"choix": x["choix"]}, resources=[], dependencies=[], constraints=[{"id": k["id"], "non_negotiable": True, "satisfied": k["id"] not in x["ecarts"]} for k in c.get("contraintes") or []], preserve=c.get("proteges") or [],
                                   expected_effects=x["indicateurs"], adverse_effects=lignes[n]["degrade"], validation_method="calcul sur les données du contrat, refait par un second chemin", rollback={"choix": "valeurs d'origine conservées"}, provenance={"sources": ["p1:contrat:" + o["contrat_sha256"][:16]]}))
    tri = {r["candidate_id"][4:]: r["admissible_for_review"] for r in O.compare_candidates(cs, criteria=[{"id": i, "origin": "contrat"} for i in ind])["candidates"]} if cs else {}
    adm = [n for n in lignes if tri[n]]
    for n in lignes:
        lignes[n]["dominee_par"] = [m for m in adm if m != n and _mieux(ind, p["propositions"][m]["indicateurs"], p["propositions"][n]["indicateurs"])]
    nd = [n for n in adm if not lignes[n]["dominee_par"]]
    utiles = [n for n in nd if lignes[n]["ameliore"]]
    arb = []
    for a, b in itertools.combinations(ind, 2):                                # deux objectifs s'opposent quand passer d'une proposition à l'autre gagne sur l'un et perd sur l'autre
        for m, n in itertools.combinations(nd, 2):
            x, y = p["propositions"][m]["indicateurs"], p["propositions"][n]["indicateurs"]
            g = [(y[i] - x[i]) * (1 if ind[i]["sens"] == "max" else -1) for i in (a, b)]
            if g[0] * g[1] < 0:
                arb.append({"objectifs": [a, b], "de": m, "vers": n, "ecarts": {a: MD._net(y[a] - x[a]), b: MD._net(y[b] - x[b])}})
    return {"contrat_sha256": o["contrat_sha256"], "propositions": lignes, "admissibles": adm, "non_dominees": nd, "utiles": utiles, "arbitrages": arb[:20], "arbitrages_total": len(arb), "selon_preferences": _preferer(c, p, nd), "classement": None, "classement_motif": "aucune pondération universelle : le choix appartient à une personne", "verdict": "PROPOSITIONS_A_RELIRE" if utiles else p.get("motif") or "AUCUNE_AMELIORATION_TROUVEE"}


def _preferer(c: dict, p: dict, noms: list) -> dict | None:
    """Préférences DÉCLARÉES par l'organisation : seuils successifs, puis le premier indicateur nommé sans seuil. P1 les applique, il ne les invente pas."""
    if not c.get("preferences"):
        return None
    reste, trace = list(noms), []
    for q in c["preferences"]:
        i = q["indicateur"]
        v = lambda n: p["propositions"][n]["indicateurs"][i]  # noqa: E731
        if "au_plus" in q or "au_moins" in q:
            garde = [n for n in reste if v(n) <= q.get("au_plus", v(n)) and v(n) >= q.get("au_moins", v(n))]
        else:
            m = (min if c["indicateurs"][i]["sens"] == "min" else max)(map(v, reste), default=None)
            garde = [n for n in reste if v(n) == m]
        trace.append({"preference": q, "restent": garde})
        if not garde:
            return {"origine": "DECLAREE", "retenue": None, "motif": "PREFERENCES_INTENABLES", "trace": trace}
        reste = garde
    return {"origine": "DECLAREE", "retenue": reste[0] if len(reste) == 1 else None, "ex_aequo": reste if len(reste) > 1 else [], "trace": trace}


def qualifier(o: dict, p: dict, cmp_: dict) -> dict:
    """Second chemin : les tables modifiées sont reconstruites hors SQL, remontées dans une base neuve, et tout est recalculé."""
    c, ko = o["contrat"], []
    if N._sha(c) != o["contrat_sha256"]:
        ko.append("CONTRAT_MODIFIE_EN_ROUTE")
    if mesurer(c["tables"], c["indicateurs"])[0] != o["initial"]:
        ko.append("ETAT_INITIAL_NON_RETROUVE")
    prot = lambda t: {q: [x[q.split(".")[1]] for x in t[q.split(".")[0]]] for q in c.get("proteges") or []}  # noqa: E731
    for n in cmp_["admissibles"]:
        x = p["propositions"][n]
        t = appliquer(c["tables"], c, x["choix"])
        v = mesurer(t, c["indicateurs"])[0]
        if v != x["indicateurs"] or any(cmp_["propositions"][n]["effets"][i]["apres"] != v[i] for i in v):
            ko.append("CHIFFRE_NON_RETROUVE:" + n)
        if _ecarts(c, v):
            ko.append("CONTRAINTE_NON_TENUE:" + n)
        if prot(t) != prot(c["tables"]):
            ko.append("DONNEE_PROTEGEE_MODIFIEE:" + n)
        if any(v2 not in next(l["valeurs"] for l in c["leviers"] if l["id"] == k) and v2 != _actuel(c, next(l for l in c["leviers"] if l["id"] == k)) for k, v2 in x["choix"].items()):
            ko.append("VALEUR_HORS_LEVIER:" + n)
    return {"contrat_sha256": o["contrat_sha256"], "verdict": "QUALIFIEES_EN_LABORATOIRE" if cmp_["admissibles"] and not ko else "REFUSEES" if ko else "RIEN_A_QUALIFIER", "verifiees": len(cmp_["admissibles"]), "ecarts": ko}


def confirmer(o: dict, cmp_: dict, executions: dict, amont: dict) -> dict:
    """MESURE. Deux preuves distinctes : le gain tient-il sur des données que la recherche n'a pas vues ; une exécution réelle l'a-t-elle observé ?"""
    c, out = o["contrat"], {}
    if c.get("controle"):
        try:
            v0 = mesurer(c["controle"], c["indicateurs"])[0]
        except (OptimisationRefusee, MD.MetierRefuse) as exc:
            raise OptimisationRefusee("CONTROLE_ILLISIBLE:" + str(exc)) from exc
        for n in cmp_["utiles"]:
            v = mesurer(appliquer(c["controle"], c, cmp_["propositions"][n]["choix"]), c["indicateurs"])[0]
            s = {i: (v[i] - v0[i]) * (1 if c["indicateurs"][i]["sens"] == "max" else -1) for i in cmp_["propositions"][n]["ameliore"]}
            out[n] = {"etat": "CONFIRME_SUR_LE_CONTROLE" if s and min(s.values()) > 0 and not _ecarts(c, v) else "NON_CONFIRME", "avant": v0, "apres": v, "contraintes_non_tenues": _ecarts(c, v)}
    reel = {}
    for n, x in (executions or {}).items():
        if (amont.get(x.get("etape")) or {}).get("etat") != "FAITE":
            raise OptimisationRefusee(f"MESURE_SANS_EXECUTION_AMONT:{n}")
        a, b = x["avant"], x["apres"]
        reel[n] = {"avant": a, "apres": b, "unite": x.get("unite"), "etape": x["etape"], "sortie_sha256": amont[x["etape"]]["sortie_sha256"], "nature": "DEMONTRE" if x.get("concluant", True) and (b > a if x.get("sens") == "max" else b < a) else "NON_CONCLUANT"}
    return {"contrat_sha256": o["contrat_sha256"], "controle": out or "AUCUNE_DONNEE_DE_CONTROLE", "executions_reelles": reel or "AUCUNE", 
            "nature_des_gains": {"executions": {n: x["nature"] for n, x in reel.items()} or "AUCUNE", "propositions": "SIMULE_ET_CONFIRME" if any(x["etat"].startswith("CONFIRME") for x in out.values()) else "SIMULE_OU_ESTIME"}}          # une exécution ne démontre que ce qu'elle a exécuté : elle ne requalifie pas les autres propositions


def restituer(o: dict, d: dict, cmp_: dict, q: dict, m: dict) -> dict:
    if q["ecarts"]:
        raise OptimisationRefusee("RESTITUTION_NON_QUALIFIEE:" + q["ecarts"][0])
    c = o["contrat"]
    fiche = lambda n: {**{k: cmp_["propositions"][n][k] for k in ("origine", "choix", "effets", "ameliore", "degrade")}, "controle": m["controle"].get(n, {}).get("etat") if isinstance(m["controle"], dict) else None}  # noqa: E731
    return {"nature": "PROPOSITIONS", "domaine": c["domaine"], "objectif": c["objectif"], "verdict": cmp_["verdict"], "initial": o["initial"], "insuffisances": d["insuffisances"], "a_relire": {n: fiche(n) for n in cmp_["utiles"]}, "refusees": {n: x["refus"] for n, x in cmp_["propositions"].items() if x["refus"]}, "arbitrages": cmp_["arbitrages"], "selon_preferences": cmp_["selon_preferences"],
            "nature_des_gains": m["nature_des_gains"], "executions_reelles": m["executions_reelles"], "gains_reels_hors_laboratoire": "NON_MESURES", "decision": "une personne choisit ; rien n'est appliqué", "decision_authority": "KX108_ONLY", "applique": False}


def etape(e: dict, ctx: dict) -> dict:
    """Une étape de la chaîne. Chaque sortie porte l'empreinte du contrat : une étape nourrie par un autre contrat est refusée."""
    n = e.get("etape")
    if n not in ETAPES or set(e) - {"etape", "contrat", "tables", "controle", "observation", "diagnostic", "contraintes", "propositions", "comparaison", "qualification", "mesure", "executions"}:
        raise OptimisationRefusee(f"ETAPE_INCONNUE:{n}")
    if n == "OBSERVATION":
        c = {**e["contrat"], "tables": {**(e["contrat"].get("tables") or {}), **(e.get("tables") or {})}}
        if e.get("controle"):
            c["controle"] = {**(c.get("controle") or {}), **e["controle"]}
        r = observer(verifier(c))
    else:
        o = e["observation"]
        if x := [k for k in ("diagnostic", "contraintes", "propositions", "comparaison", "qualification", "mesure") if k in e and e[k]["contrat_sha256"] != o["contrat_sha256"]]:
            raise OptimisationRefusee("ETAPES_DE_CONTRATS_DIFFERENTS:" + ",".join(x))
        r = {"DIAGNOSTIC": lambda: diagnostiquer(o), "CONTRAINTES": lambda: contraindre(o), "PROPOSITIONS": lambda: proposer(o, e["contraintes"]), "COMPARAISON": lambda: comparer(o, e["propositions"]), "QUALIFICATION": lambda: qualifier(o, e["propositions"], e["comparaison"]),
             "MESURE": lambda: confirmer(o, e["comparaison"], e.get("executions"), ctx.get("amont") or {}), "RESTITUTION": lambda: restituer(o, e["diagnostic"], e["comparaison"], e["qualification"], e["mesure"])}[n]()
    ko = r.get("ecarts") if n == "QUALIFICATION" else None
    return {"conforme": not ko, "raisons": ko or [], "sortie": r}


def etapes(contrat, *, roles: tuple[str, str] = ("pilote", "verificateur"), tables: dict | None = None, controle: dict | None = None, executions: dict | None = None, prefixe: str = "", accord: bool = True) -> list[dict]:
    """Les huit étapes dans la langue du workflow métier. `tables` : {nom: renvoi} vers ce que des étapes précédentes ont réellement lu. La restitution attend une personne ; `accord=False` quand une étape finale commune porte cette attente."""
    a, b = roles
    d = lambda i: {"$de": prefixe + i, "champ": ""}  # noqa: E731
    o = {"observation": d("observation")}
    e = lambda n, r, **x: {"id": prefixe + n.lower(), "role": r, "action": "optimisation.etape", "entree": {"etape": n, **x}}  # noqa: E731
    return [e("OBSERVATION", a, contrat=contrat, **({"tables": tables} if tables else {}), **({"controle": controle} if controle else {})), e("DIAGNOSTIC", a, **o), e("CONTRAINTES", b, **o), e("PROPOSITIONS", a, **o, contraintes=d("contraintes")), e("COMPARAISON", a, **o, propositions=d("propositions")),
            e("QUALIFICATION", b, **o, propositions=d("propositions"), comparaison=d("comparaison")), e("MESURE", b, **o, comparaison=d("comparaison"), **({"executions": executions} if executions else {})),
            {**e("RESTITUTION", a, **o, diagnostic=d("diagnostic"), comparaison=d("comparaison"), qualification=d("qualification"), mesure=d("mesure")), **({"approbation": True} if accord else {})}]


def derouler(contrat: dict, *, ctx: dict | None = None) -> dict:
    """La même chaîne sans mission, pour la ligne de commande : lecture et calcul seulement."""
    s: dict = {}
    noms = {"DIAGNOSTIC": (), "CONTRAINTES": (), "PROPOSITIONS": ("contraintes",), "COMPARAISON": ("propositions",), "QUALIFICATION": ("propositions", "comparaison"), "MESURE": ("comparaison",), "RESTITUTION": ("diagnostic", "comparaison", "qualification", "mesure")}
    s["observation"] = etape({"etape": "OBSERVATION", "contrat": contrat}, ctx or {})["sortie"]
    for n, k in noms.items():
        s[n.lower()] = etape({"etape": n, "observation": s["observation"], **{x: s[x] for x in k}}, ctx or {})["sortie"]
    return s


def comparer_programmes(e: dict, ctx: dict) -> dict:
    """Raccorde l'organe de METADATA-04 : plusieurs versions d'une fonction, mesurées dans le bac à sable (durée, mémoire, instructions, croissance). Gains DEMONTRES sur ce poste."""
    import obsidia_p1_engineering_projects_v1 as EP
    import obsidia_p1_optimization_depth_v1 as OD
    from obsidia_p1_workflow_functions_v1 import _champs
    _champs(e, ("avant", "propositions", "fonctions", "objectif", "cas", "gabarit", "tailles"))
    r = N._muet(OD.comparer_propositions, e["avant"], e["propositions"], e["fonctions"], objectif=e["objectif"], cas=e["cas"], gabarit=e["gabarit"], tailles=e["tailles"], tester=EP.run_sandbox_tests)
    return {"conforme": bool(r["admissibles"]), "raisons": [] if r["admissibles"] else ["AUCUNE_PROPOSITION_RECEVABLE"], "sortie": r}


FONCTIONS = {"optimisation.etape": etape, "outil.comparer": comparer_programmes}
