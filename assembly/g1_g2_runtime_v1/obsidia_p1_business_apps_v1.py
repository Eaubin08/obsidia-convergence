"""P1-FUNCTIONAL-03 : CONSTRUIRE des outils de gestion depuis un modèle déclaré — une capacité commune, pas onze logiciels.

Un modèle = entités (champs typés, clé, états et passages permis, effets sur une autre entité), indicateurs, exemples. Le candidat est un programme PUR : il reçoit un état et des
commandes, il rend le nouvel état et les refus ; il ne lit ni n'écrit rien. La conservation dans la durée reste celle du service. Les cas d'essai viennent du modèle, jamais du code produit.
Avant de construire, P1 regarde ce qui existe : réutiliser, adapter, faire évoluer, composer ; construire vient ensuite ; une demande qui exige un effet réel est refusée et motivée.
"""
from __future__ import annotations

import copy

TYPES = {"entier": int, "nombre": (int, float), "texte": str}
MESURES = ("nombre", "somme", "moyenne", "min", "max")
_REGISTRE = '''
def _type_ok(genre, v):
    if isinstance(v, bool):
        return False
    return isinstance(v, {"entier": int, "nombre": (int, float), "texte": str}[genre])


def _champ(etat, entite, nom, v):
    x = MODELE["entites"][entite]["champs"][nom]
    if not _type_ok(x["type"], v):
        return nom + ":TYPE"
    if ("min" in x and v < x["min"]) or ("max" in x and v > x["max"]):
        return nom + ":BORNES"
    if "valeurs" in x and v not in x["valeurs"]:
        return nom + ":VALEUR"
    if "vers" in x and v not in etat[x["vers"]]:
        return nom + ":REFERENCE_ABSENTE"
    return None


def _creer(etat, entite, donnees):
    m = MODELE["entites"][entite]
    inconnus = sorted(set(donnees) - set(m["champs"]))
    if inconnus:
        return "CHAMP_INCONNU:" + inconnus[0], None
    fiche = {}
    for nom, x in m["champs"].items():
        if donnees.get(nom) is None:
            if x.get("requis", True):
                return nom + ":ABSENT", None
            continue
        r = _champ(etat, entite, nom, donnees[nom])
        if r:
            return r, None
        fiche[nom] = donnees[nom]
    if fiche[m["cle"]] in etat[entite]:
        return "CLE_DEJA_PRISE", None
    if m.get("etats"):
        fiche["etat"] = m["etats"][0]
    return None, fiche


def _passer(etat, entite, fiche, vers):
    m = MODELE["entites"][entite]
    p = [x for x in m.get("passages", []) if x["de"] == fiche.get("etat") and x["vers"] == vers]
    if not p:
        return "PASSAGE_INTERDIT:" + str(fiche.get("etat")) + "->" + str(vers), []
    changes = []
    for f in p[0].get("effets", []):
        cible = m["champs"][f["par"]]["vers"]
        cle = fiche[f["par"]]
        v = etat[cible][cle][f["champ"]] + f["signe"] * fiche[f["valeur"]]
        r = _champ(etat, cible, f["champ"], v)
        if r:
            return "EFFET_REFUSE:" + cible + "." + r, []
        changes.append([cible, cle, f["champ"], v])
    return None, changes


def initial():
    return {e: {} for e in MODELE["entites"]}


def appliquer(etat, commandes):
    etat = {e: {k: dict(v) for k, v in etat.get(e, {}).items()} for e in MODELE["entites"]}
    refus = []
    for rang, c in enumerate(commandes):
        e, op, r = c.get("entite"), c.get("op"), None
        if e not in etat:
            r = "ENTITE_INCONNUE"
        elif op == "creer":
            r, fiche = _creer(etat, e, c.get("donnees") or {})
            if not r:
                etat[e][fiche[MODELE["entites"][e]["cle"]]] = fiche
        elif op not in ("modifier", "passer"):
            r = "COMMANDE_INCONNUE"
        elif c.get("cle") not in etat[e]:
            r = "FICHE_ABSENTE"
        elif op == "modifier":
            for nom, v in (c.get("donnees") or {}).items():
                r = r or ("CLE_NON_MODIFIABLE" if nom == MODELE["entites"][e]["cle"] else "CHAMP_INCONNU:" + nom if nom not in MODELE["entites"][e]["champs"] else _champ(etat, e, nom, v))
            if not r:
                etat[e][c["cle"]].update(c.get("donnees") or {})
        else:
            r, changes = _passer(etat, e, etat[e][c["cle"]], c.get("vers"))
            if not r:
                for cible, cle, champ, v in changes:
                    etat[cible][cle][champ] = v
                etat[e][c["cle"]]["etat"] = c["vers"]
        if r:
            refus.append([rang, r])
    return {"etat": etat, "refus": refus}


def _mesurer(genre, vs):
    if genre == "nombre":
        return len(vs)
    if genre == "somme":
        return sum(vs)
    if not vs:
        return None
    return sum(vs) / len(vs) if genre == "moyenne" else min(vs) if genre == "min" else max(vs)


def indicateurs(etat):
    out = {}
    for nom, i in MODELE["indicateurs"].items():
        fs = [f for f in etat[i["entite"]].values() if all(f.get(k) == v for k, v in i.get("si", {}).items())]
        val = lambda g: [f[i["champ"]] for f in g if f.get(i["champ"]) is not None] if i.get("champ") else g
        if i.get("par"):
            out[nom] = {str(g): _mesurer(i["mesure"], val([f for f in fs if f.get(i["par"]) == g])) for g in sorted({f.get(i["par"]) for f in fs}, key=str)}
        else:
            out[nom] = _mesurer(i["mesure"], val(fs))
    return out
'''
_MIGRER = '''

def migrer(etat):
    out = initial()
    for e, m in MODELE["entites"].items():
        for cle, fiche in etat.get(e, {}).items():
            neuve = {k: v for k, v in fiche.items() if k in m["champs"] or (k == "etat" and m.get("etats"))}
            for k, v in MIGRATION["defauts"].get(e, {}).items():
                neuve.setdefault(k, v)
            if m.get("etats"):
                neuve["etat"] = MIGRATION["etats"].get(e, {}).get(neuve.get("etat"), neuve.get("etat", m["etats"][0]))
            out[e][cle] = neuve
    return out
'''


class ModeleRefuse(ValueError):
    pass


def _bon(x: dict, v) -> bool:
    return not isinstance(v, bool) and isinstance(v, TYPES[x["type"]]) and v >= x.get("min", v) and v <= x.get("max", v) and v in x.get("valeurs", [v])


def verifier(m: dict) -> dict:
    """Un modèle incohérent est refusé avant toute construction, en nommant l'endroit."""
    if set(m) - {"entites", "indicateurs", "exemples", "cas", "effets_reels"} or not m.get("entites"):
        raise ModeleRefuse("MODELE_ILLISIBLE")
    if m.get("effets_reels"):
        raise ModeleRefuse("IMPOSSIBLE_EN_LABORATOIRE:" + ",".join(m["effets_reels"]) + " : exige un effet réel, réservé à KX108")
    es = m["entites"]
    for n, e in es.items():
        if set(e) - {"champs", "cle", "etats", "passages"} or not n.isidentifier() or e.get("cle") not in e.get("champs", {}) or "etat" in e["champs"]:
            raise ModeleRefuse("ENTITE_ILLISIBLE:" + n)
        if e["champs"][e["cle"]].get("type") != "texte" or not e["champs"][e["cle"]].get("requis", True):
            raise ModeleRefuse(f"CLE_NON_TEXTUELLE:{n}")                      # les clés deviennent des noms dans l'état conservé
        for c, x in e["champs"].items():
            if set(x) - {"type", "requis", "min", "max", "valeurs", "vers", "defaut"} or x.get("type") not in TYPES or not c.isidentifier():
                raise ModeleRefuse(f"CHAMP_ILLISIBLE:{n}.{c}")
            if x.get("vers") and x["vers"] not in es:
                raise ModeleRefuse(f"REFERENCE_VERS_INCONNUE:{n}.{c}")
        for p in e.get("passages") or []:
            if set(p) - {"de", "vers", "effets"} or not {p.get("de"), p.get("vers")} <= set(e.get("etats") or []):
                raise ModeleRefuse(f"PASSAGE_ILLISIBLE:{n}:{p.get('de')}->{p.get('vers')}")
            for f in p.get("effets") or []:
                v = e["champs"].get(f.get("par"), {}).get("vers")
                if not v or f.get("signe") not in (1, -1) or es[v]["champs"].get(f.get("champ"), {}).get("type") not in ("entier", "nombre") or e["champs"].get(f.get("valeur"), {}).get("type") not in ("entier", "nombre"):
                    raise ModeleRefuse(f"EFFET_ILLISIBLE:{n}:{p['de']}->{p['vers']}")
        if inacc := set(e.get("etats") or []) - _atteints(e):
            raise ModeleRefuse(f"ETAT_INACCESSIBLE:{n}:{','.join(sorted(inacc))}")
    for n, i in (m.get("indicateurs") or {}).items():
        e = es.get(i.get("entite"))
        noms = {*(e or {}).get("champs", {}), *(["etat"] if (e or {}).get("etats") else [])}
        if e is None or i.get("mesure") not in MESURES or (i["mesure"] != "nombre" and e["champs"].get(i.get("champ"), {}).get("type") not in ("entier", "nombre")) or {*(i.get("si") or {}), *([i["par"]] if i.get("par") else [])} - noms:
            raise ModeleRefuse("INDICATEUR_ILLISIBLE:" + n)
    ex = m.get("exemples") or {}
    for n in es:
        x = ex.get(n)
        if not x or not all(_bon(es[n]["champs"].get(c, {"type": "texte", "valeurs": []}), v) for c, v in x.items()) or any(c not in x for c, y in es[n]["champs"].items() if y.get("requis", True)):
            raise ModeleRefuse("EXEMPLE_ABSENT_OU_INVALIDE:" + n)
        if ko := [c for c, y in es[n]["champs"].items() if y.get("vers") and c in x and x[c] != ex.get(y["vers"], {}).get(es[y["vers"]]["cle"])]:
            raise ModeleRefuse(f"EXEMPLES_NON_RELIES:{n}.{ko[0]}")
    _ordre(m)
    return m


def _atteints(e: dict) -> set:
    vus = set((e.get("etats") or [])[:1])
    while n := {p["vers"] for p in e.get("passages") or [] if p["de"] in vus} - vus:
        vus |= n
    return vus


def _ordre(m: dict) -> list[str]:
    dep = {n: {x["vers"] for x in e["champs"].values() if x.get("vers") and x.get("requis", True)} - {n} for n, e in m["entites"].items()}
    out: list = []
    while len(out) < len(dep):
        p = sorted(n for n in dep if n not in out and dep[n] <= set(out))
        if not p:
            raise ModeleRefuse("REFERENCES_CIRCULAIRES:" + ",".join(sorted(set(dep) - set(out))))
        out += p
    return out


# ───────────── cas d'essai, tirés du modèle ─────────────
def _attendu(m: dict, fiches: dict) -> dict:
    """Valeurs des indicateurs calculées ici, sans passer par le programme produit."""
    out = {}
    for n, i in (m.get("indicateurs") or {}).items():
        gs: dict = {}
        for f in fiches[i["entite"]].values():
            if not all(f.get(k) == v for k, v in (i.get("si") or {}).items()):
                continue
            if i["mesure"] == "nombre" or f.get(i["champ"]) is not None:
                gs.setdefault(str(f.get(i["par"])) if i.get("par") else "", []).append(1 if i["mesure"] == "nombre" else f[i["champ"]])
            else:
                gs.setdefault(str(f.get(i["par"])) if i.get("par") else "", [])
        f = {"nombre": len, "somme": sum, "moyenne": lambda v: sum(v) / len(v) if v else None, "min": lambda v: min(v, default=None), "max": lambda v: max(v, default=None)}[i["mesure"]]
        out[n] = {k: f(gs[k]) for k in sorted(gs)} if i.get("par") else f(gs.get("", []))
    return out


def cas(m: dict) -> list[dict]:
    es, ex, ordre, out = m["entites"], m["exemples"], _ordre(m), []
    creer = {n: {"op": "creer", "entite": n, "donnees": ex[n]} for n in es}
    fiche = lambda n: {**ex[n], **({"etat": es[n]["etats"][0]} if es[n].get("etats") else {})}  # noqa: E731
    base = [creer[n] for n in ordre]
    plein = {n: {ex[n][es[n]["cle"]]: fiche(n)} for n in es}
    dire = lambda nom, cmd, attendu: out.append({"nom": nom, "expression": f"appliquer(initial(), {cmd!r})" + ("['refus']" if isinstance(attendu, list) else ""), "attendu": attendu})  # noqa: E731
    dire("exemples-acceptes", base, {"etat": plein, "refus": []})
    dire("cle-en-double", [*base, creer[ordre[0]]], [[len(base), "CLE_DEJA_PRISE"]])
    dire("entite-inconnue", [{"op": "creer", "entite": "\u0000", "donnees": {}}], [[0, "ENTITE_INCONNUE"]])
    dire("commande-inconnue", [*base, {"op": "effacer", "entite": ordre[0], "cle": ex[ordre[0]][es[ordre[0]]["cle"]]}], [[len(base), "COMMANDE_INCONNUE"]])
    dire("fiche-absente", [{"op": "modifier", "entite": ordre[0], "cle": "\u0000", "donnees": {}}], [[0, "FICHE_ABSENTE"]])
    for n in ordre:
        e, avant = es[n], base[:ordre.index(n)]
        essai = lambda nom, d, r: dire(f"{n}-{nom}", [*avant, {"op": "creer", "entite": n, "donnees": d}], [[len(avant), r]])  # noqa: B023,E731
        essai("champ-inconnu", {**ex[n], "zz_inconnu": 1}, "CHAMP_INCONNU:zz_inconnu")
        for c, x in e["champs"].items():
            if x.get("requis", True):
                essai(c + "-absent", {k: v for k, v in ex[n].items() if k != c}, c + ":ABSENT")
            essai(c + "-type", {**ex[n], c: 7 if x["type"] == "texte" else "7"}, c + ":TYPE")
            for k, d in (("min", -1), ("max", 1)):
                if k in x and x["type"] != "texte":
                    essai(f"{c}-hors-{k}", {**ex[n], c: x[k] + d}, c + ":BORNES")
            if x.get("valeurs"):
                essai(c + "-valeur", {**ex[n], c: "\u0000" if x["type"] == "texte" else max(x["valeurs"]) + 1}, c + (":BORNES" if x["type"] != "texte" and "max" in x and max(x["valeurs"]) + 1 > x["max"] else ":VALEUR"))
            elif x.get("vers") and c != e["cle"]:
                essai(c + "-reference", {**ex[n], c: "\u0000"}, c + ":REFERENCE_ABSENTE")
        cle = ex[n][e["cle"]]
        for p in e.get("passages") or []:                                      # chaque passage : le chemin le plus court y mène, puis l'effet calculé ici est attendu
            chemin = _chemin(e, p["de"])
            mv = [{"op": "passer", "entite": n, "cle": cle, "vers": v} for v in [*chemin, p["vers"]]]
            etat = _suivre(m, plein, n, cle, [*chemin, p["vers"]])
            dire(f"{n}-{p['de']}-vers-{p['vers']}", [*base, *mv], {"etat": etat, "refus": []} if etat else [[len(base) + len(mv) - 1, _refus_effet(m, plein, n, cle, chemin, p)]])
            for f in p.get("effets") or []:
                cible, champ = e["champs"][f["par"]]["vers"], f["champ"]
                b, y = ("min", es[cible]["champs"][champ].get("min")) if f["signe"] < 0 else ("max", es[cible]["champs"][champ].get("max"))
                if y is not None and etat and not chemin and _bon(e["champs"][f["valeur"]], q := abs(ex[cible][champ] - y) + 1):
                    trop = [{**creer[n], "donnees": {**ex[n], f["valeur"]: q}} if k["entite"] == n else k for k in base]
                    dire(f"{n}-effet-au-dela-du-{b}", [*trop, mv[-1]], [[len(base), f"EFFET_REFUSE:{cible}.{champ}:BORNES"]])
        for d in e.get("etats") or []:                                         # depuis chaque état, et pas seulement le premier, tout passage non prévu est refusé ; un refus ne change rien, un seul cas suffit donc par état
            chemin = _chemin(e, d)
            if _suivre(m, plein, n, cle, chemin) is None:
                continue
            interdits = [v for v in e["etats"] if v not in {p["vers"] for p in e.get("passages") or [] if p["de"] == d}]
            mv = [{"op": "passer", "entite": n, "cle": cle, "vers": v} for v in [*chemin, *interdits]]
            if interdits:
                dire(f"{n}-passages-interdits-depuis-{d}", [*base, *mv], [[len(base) + len(chemin) + k, f"PASSAGE_INTERDIT:{d}->{v}"] for k, v in enumerate(interdits)])
    if m.get("indicateurs"):
        out.append({"nom": "indicateurs", "expression": f"indicateurs(appliquer(initial(), {base!r})['etat'])", "attendu": _attendu(m, plein)})
        out.append({"nom": "indicateurs-a-vide", "expression": "indicateurs(initial())", "attendu": _attendu(m, {n: {} for n in es})})
    return out + copy.deepcopy(m.get("cas") or [])


def _chemin(e: dict, but: str) -> list[str]:
    file = [[e["etats"][0]]]
    while file:
        c = file.pop(0)
        if c[-1] == but:
            return c[1:]
        file += [[*c, p["vers"]] for p in e["passages"] if p["de"] == c[-1] and p["vers"] not in c]
    return []


def _suivre(m, plein, n, cle, etats) -> dict | None:
    s = copy.deepcopy(plein)
    e, f = m["entites"][n], s[n][cle]
    for v in etats:
        p = next(x for x in e["passages"] if x["de"] == f["etat"] and x["vers"] == v)
        for y in p.get("effets") or []:
            c = e["champs"][y["par"]]["vers"]
            t = s[c][f[y["par"]]]
            t[y["champ"]] += y["signe"] * f[y["valeur"]]
            if not _bon(m["entites"][c]["champs"][y["champ"]], t[y["champ"]]):
                return None
        f["etat"] = v
    return s


def _refus_effet(m, plein, n, cle, chemin, p) -> str:
    y = p["effets"][0]
    return f"EFFET_REFUSE:{m['entites'][n]['champs'][y['par']]['vers']}.{y['champ']}:BORNES"


# ───────────── produire ─────────────
def _programme(m: dict, extra: str = "", migration: dict | None = None) -> str:
    noyau = {"entites": m["entites"], "indicateurs": m.get("indicateurs") or {}}
    return f"MODELE = {noyau!r}\n" + (f"MIGRATION = {migration!r}\n" if migration is not None else "") + "\n" + _REGISTRE + extra


def registre(m: dict) -> tuple[str, list[dict], list[str]]:
    verifier(m)
    return _programme(m), cas(m), ["initial", "appliquer", "indicateurs"]


def difference(a: dict, b: dict) -> dict:
    """Ce qu'une évolution garde, ajoute, retire ou contredit."""
    pertes, ajouts, conflits = [], [], []
    for n, e in a["entites"].items():
        f = b["entites"].get(n)
        if f is None:
            pertes.append("ENTITE:" + n)
            continue
        if f["cle"] != e["cle"]:
            conflits.append(f"CLE:{n}")
        for c, x in e["champs"].items():
            y = f["champs"].get(c)
            if y is None:
                pertes.append(f"CHAMP:{n}.{c}")
            elif y["type"] != x["type"] and (x["type"], y["type"]) != ("entier", "nombre"):
                conflits.append(f"TYPE:{n}.{c}:{x['type']}->{y['type']}")
            else:
                if any((k in y and k not in x) or (k in y and (y[k] > x[k] if k == "min" else y[k] < x[k])) for k in ("min", "max")) or ("valeurs" in y and not set(x.get("valeurs") or ["\u0000"]) <= set(y["valeurs"])):
                    conflits.append(f"REGLE_PLUS_STRICTE:{n}.{c}")            # une fiche déjà enregistrée pourrait devenir invalide
                if y.get("requis", True) and not x.get("requis", True):
                    conflits.append(f"DEVENU_OBLIGATOIRE:{n}.{c}") if "defaut" not in y else None
        ajouts += [f"CHAMP:{n}.{c}" for c in f["champs"] if c not in e["champs"]]
        pertes += [f"ETAT:{n}.{s}" for s in e.get("etats") or [] if s not in (f.get("etats") or [])]
        ajouts += [f"ETAT:{n}.{s}" for s in f.get("etats") or [] if s not in (e.get("etats") or [])]
        pas = lambda z: {(p["de"], p["vers"], repr(p.get("effets") or [])) for p in z.get("passages") or []}  # noqa: E731
        pertes += [f"PASSAGE:{n}:{p[0]}->{p[1]}" for p in sorted(pas(e) - pas(f)) if p[0] in (f.get("etats") or []) and p[1] in (f.get("etats") or [])]
        ajouts += [f"PASSAGE:{n}:{p[0]}->{p[1]}" for p in sorted(pas(f) - pas(e))]
    ajouts += ["ENTITE:" + n for n in b["entites"] if n not in a["entites"]]
    ia, ib = a.get("indicateurs") or {}, b.get("indicateurs") or {}
    pertes += ["INDICATEUR:" + n for n in ia if n not in ib]
    conflits += ["INDICATEUR_REDEFINI:" + n for n in ia if n in ib and ia[n] != ib[n]]
    ajouts += ["INDICATEUR:" + n for n in ib if n not in ia]
    return {"pertes": sorted(pertes), "ajouts": sorted(ajouts), "conflits": sorted(conflits)}


def evoluer(c: dict) -> tuple[str, list[dict], list[str], dict]:
    """{avant, apres, pertes_acceptees, etats} → nouvelle version ET migration des données déjà enregistrées. Une perte non acceptée arrête tout."""
    a, b = verifier(c["avant"]), verifier(c["apres"])
    d, ren = difference(a, b), c.get("etats") or {}
    portees = {f"ETAT:{n}.{s}" for n, x in ren.items() for s, v in x.items() if v in (b["entites"].get(n, {}).get("etats") or [])}
    if x := [p for p in d["pertes"] if p not in portees and p not in (c.get("pertes_acceptees") or [])]:
        raise ModeleRefuse("PERTE_NON_ACCEPTEE:" + ",".join(x))
    if d["conflits"]:
        raise ModeleRefuse("EVOLUTION_INCOMPATIBLE:" + ",".join(d["conflits"]))
    defauts: dict = {}
    for n, e in b["entites"].items():
        for ch, x in e["champs"].items():
            if n in a["entites"] and x.get("requis", True) and (ch not in a["entites"][n]["champs"] or not a["entites"][n]["champs"][ch].get("requis", True)):
                if "defaut" not in x or not _bon(x, x["defaut"]):
                    raise ModeleRefuse(f"CHAMP_NOUVEAU_SANS_DEFAUT:{n}.{ch}")
                defauts.setdefault(n, {})[ch] = x["defaut"]
    mig = {"defauts": defauts, "etats": ren}
    ancien = {n: {a["exemples"][n][e["cle"]]: {**a["exemples"][n], **({"etat": e["etats"][0]} if e.get("etats") else {})}} for n, e in a["entites"].items()}
    neuf: dict = {n: {} for n in b["entites"]}
    for n in b["entites"]:
        for k, f in ancien.get(n, {}).items():
            g = {x: v for x, v in f.items() if x in b["entites"][n]["champs"]} | {x: v for x, v in defauts.get(n, {}).items() if x not in f}
            if b["entites"][n].get("etats"):
                g["etat"] = ren.get(n, {}).get(f.get("etat"), f.get("etat", b["entites"][n]["etats"][0]))
            neuf[n][k] = g
    cs = cas(b) + [{"nom": "migration-des-fiches", "expression": f"migrer({ancien!r})", "attendu": neuf}, {"nom": "migration-rejouee", "expression": f"migrer(migrer({ancien!r}))", "attendu": neuf}, {"nom": "migration-a-vide", "expression": "migrer({})", "attendu": {n: {} for n in b["entites"]}}]
    garde = [{**k, "nom": "ancien-" + k["nom"]} for k in a.get("cas") or [] if not d["pertes"] and not defauts]          # scénarios de l'ancienne version, rejoués tels quels quand rien ne les rend caducs
    return _programme(b, _MIGRER, mig), cs + garde, ["initial", "appliquer", "indicateurs", "migrer"], {**d, "pertes_acceptees": sorted(set(d["pertes"]) & set(c.get("pertes_acceptees") or [])), "defauts": defauts}


def composer(modeles: dict[str, dict]) -> dict:
    """Réunit plusieurs modèles. Une entité commune doit être compatible des deux côtés ; sinon l'incompatibilité est nommée."""
    out: dict = {"entites": {}, "indicateurs": {}, "exemples": {}, "cas": []}
    for nom, m in modeles.items():
        for n, e in m["entites"].items():
            if n not in out["entites"]:
                out["entites"][n], out["exemples"][n] = copy.deepcopy(e), copy.deepcopy(m["exemples"][n])
                continue
            f = out["entites"][n]
            if ko := [c for c, x in e["champs"].items() if c in f["champs"] and f["champs"][c] != x] + (["cle"] if f["cle"] != e["cle"] else []) + (["etats"] if e.get("etats") and f.get("etats") and (e["etats"], e.get("passages")) != (f["etats"], f.get("passages")) else []):
                raise ModeleRefuse(f"MODELES_INCOMPATIBLES:{n}:{','.join(ko)}")
            f["champs"] |= copy.deepcopy(e["champs"])
            f.update({k: copy.deepcopy(e[k]) for k in ("etats", "passages") if e.get(k)})
            out["exemples"][n] = {**copy.deepcopy(m["exemples"][n]), **out["exemples"][n]}
        if x := [i for i, v in (m.get("indicateurs") or {}).items() if out["indicateurs"].get(i, v) != v]:
            raise ModeleRefuse("INDICATEURS_CONTRAIRES:" + ",".join(x))
        out["indicateurs"] |= copy.deepcopy(m.get("indicateurs") or {})
    return verifier(out)


# ───────────── que faire de ce besoin ? ─────────────
def _manque(dispo: dict, besoin: dict) -> list[str]:
    """Ce qui empêche l'outil disponible de servir ce besoin tel quel ; un champ obligatoire EN PLUS l'empêche aussi : les fiches du besoin seraient refusées."""
    d = difference(besoin, dispo)
    return sorted({*d["pertes"], *d["conflits"], *(f"CHAMP_OBLIGATOIRE_EN_PLUS:{n}.{c}" for n, e in dispo["entites"].items() if n in besoin["entites"] for c, x in e["champs"].items() if x.get("requis", True) and c not in besoin["entites"][n]["champs"])})


def _couvre(dispo: dict, besoin: dict) -> bool:
    return not _manque(dispo, besoin)


def choisir(besoin: dict, disponibles: list[dict]) -> dict:
    """Première voie praticable, dans l'ordre : réutiliser, adapter, faire évoluer, composer, construire. Chaque voie écartée dit pourquoi. La voie retenue est ensuite éprouvée par exécution."""
    try:
        verifier(besoin)
    except ModeleRefuse as exc:
        return {"voie": "IMPOSSIBLE", "motif": str(exc), "ecartees": [], "outils": []}
    ec, evol = [], []
    for o in disponibles:
        if _couvre(o["modele"], besoin):
            return {"voie": "REUTILISER", "outils": [o["nom"]], "ecartees": ec, "modele": o["modele"]}
        ec.append({"voie": "REUTILISER", "outil": o["nom"], "manque": _manque(o["modele"], besoin)[:8]})
    for o in disponibles:
        k = o.get("correspondance")
        if k:                                                                  # noms différents, même structure : la correspondance est déclarée, jamais devinée
            r = _renommer(o["modele"], k)
            if _couvre(r, besoin):
                return {"voie": "ADAPTER", "outils": [o["nom"]], "ecartees": ec, "modele": o["modele"], "correspondance": k}
            ec.append({"voie": "ADAPTER", "outil": o["nom"], "manque": _manque(r, besoin)[:8]})
        d = difference(o["modele"], besoin)
        if set(o["modele"]["entites"]) & set(besoin["entites"]) and not d["pertes"] and not d["conflits"] and not [1 for n, e in besoin["entites"].items() if n in o["modele"]["entites"] for c, x in e["champs"].items() if c not in o["modele"]["entites"][n]["champs"] and x.get("requis", True) and "defaut" not in x]:
            evol.append((len(d["ajouts"]), o, d))
    if evol:
        _, o, d = min(evol, key=lambda x: (x[0], x[1]["nom"]))
        comp = None if len(evol) < 2 else _composition(besoin, [x[1] for x in evol])
        return comp or {"voie": "EVOLUER", "outils": [o["nom"]], "ecartees": ec, "ajouts": d["ajouts"], "modele": o["modele"]}
    ec.append({"voie": "EVOLUER", "outil": None, "manque": ["aucun outil disponible n'est contenu dans le besoin"]})
    return _composition(besoin, disponibles) or {"voie": "CONSTRUIRE", "outils": [], "ecartees": ec}


def _composition(besoin: dict, dispo: list[dict]) -> dict | None:
    import itertools
    for n in (2, 3):
        for g in itertools.combinations(dispo, n):
            try:
                m = composer({o["nom"]: o["modele"] for o in g})
            except ModeleRefuse:
                continue
            if _couvre(m, besoin):
                return {"voie": "COMPOSER", "outils": [o["nom"] for o in g], "ecartees": [], "modele": m}
    return None


def _renommer(m: dict, k: dict) -> dict:
    """`k` : {entité disponible: {"nom": entité du besoin, "champs": {champ disponible: champ du besoin}}}."""
    ent = lambda n: k.get(n, {}).get("nom", n)  # noqa: E731
    ch = lambda n, c: k.get(n, {}).get("champs", {}).get(c, c)  # noqa: E731
    es = {}
    for n, e in m["entites"].items():
        es[ent(n)] = {**e, "cle": ch(n, e["cle"]), "champs": {ch(n, c): {**x, **({"vers": ent(x["vers"])} if x.get("vers") else {})} for c, x in e["champs"].items()},
                      **({"passages": [{**p, **({"effets": [{**f, "par": ch(n, f["par"]), "valeur": ch(n, f["valeur"]), "champ": ch(e["champs"][f["par"]]["vers"], f["champ"])} for f in p["effets"]]} if p.get("effets") else {})} for p in e["passages"]]} if e.get("passages") else {})}
    return {"entites": es, "exemples": {ent(n): {ch(n, c): v for c, v in x.items()} for n, x in m["exemples"].items()},
            "indicateurs": {i: {**x, "entite": ent(x["entite"]), **({"champ": ch(x["entite"], x["champ"])} if x.get("champ") else {}), **({"par": ch(x["entite"], x["par"])} if x.get("par") else {}), **({"si": {ch(x["entite"], c): v for c, v in x["si"].items()}} if x.get("si") else {})} for i, x in (m.get("indicateurs") or {}).items()}}


def adapter(modele: dict, k: dict) -> tuple[str, list[dict], list[str]]:
    """Façade : les commandes et l'état parlent la langue du besoin, le programme existant reste intact dessous."""
    r = _renommer(modele, k)
    table = {n: {"nom": k.get(n, {}).get("nom", n), "champs": {c: k.get(n, {}).get("champs", {}).get(c, c) for c in e["champs"]}} for n, e in modele["entites"].items()}
    facade = f'''
VERS = {table!r}
DEPUIS = {{x["nom"]: n for n, x in VERS.items()}}
_appliquer, _indicateurs, _initial = appliquer, indicateurs, initial


def _dedans(n, d):
    inverse = {{b: a for a, b in VERS[n]["champs"].items()}}
    return {{inverse.get(c, c): v for c, v in d.items()}}


def _dehors(n, d):
    return {{VERS[n]["champs"].get(c, c): v for c, v in d.items()}}


def _raison(n, r):
    for a, b in sorted(VERS.get(n, {{"champs": {{}}}})["champs"].items(), key=lambda x: -len(x[0])):
        if r.startswith(a + ":"):
            return b + r[len(a):]
    if r.startswith("EFFET_REFUSE:"):
        cible, reste = r[13:].split(".", 1)
        return "EFFET_REFUSE:" + VERS[cible]["nom"] + "." + _raison(cible, reste)
    return r


def initial():
    return {{VERS[n]["nom"]: {{}} for n in _initial()}}


def appliquer(etat, commandes):
    noms = [DEPUIS.get(c.get("entite"), c.get("entite")) for c in commandes]
    cs = [{{**c, "entite": n, **({{"donnees": _dedans(n, c["donnees"])}} if c.get("donnees") and n in VERS else {{}})}} for c, n in zip(commandes, noms)]
    r = _appliquer({{DEPUIS[n]: {{k: _dedans(DEPUIS[n], f) for k, f in x.items()}} for n, x in etat.items()}}, cs)
    return {{"etat": {{VERS[n]["nom"]: {{k: _dehors(n, f) for k, f in x.items()}} for n, x in r["etat"].items()}}, "refus": [[i, _raison(noms[i], m)] for i, m in r["refus"]]}}


def indicateurs(etat):
    return _indicateurs({{DEPUIS[n]: {{k: _dedans(DEPUIS[n], f) for k, f in x.items()}} for n, x in etat.items()}})
'''
    return _programme(modele, facade), cas(r), ["initial", "appliquer", "indicateurs"]


def etape(e: dict, ctx: dict) -> dict:
    """`construction.choisir` : la voie retenue, puis l'ÉPREUVE de l'outil réutilisé sur les cas du besoin. Un modèle qui prétend couvrir et un programme qui couvre sont deux choses."""
    import obsidia_p1_workflow_functions_v1 as WF
    WF._champs(e, ("modele",), ("disponibles",))
    r = choisir(e["modele"], e.get("disponibles") or [])
    if r["voie"] == "REUTILISER":
        src = next(o["source"] for o in e["disponibles"] if o["nom"] == r["outils"][0])
        x = WF.executer_outil({"source": src, "appels": [c for c in cas(e["modele"]) if not c["nom"].endswith("champ-inconnu") and c["nom"] not in ("exemples-acceptes", "indicateurs", "indicateurs-a-vide")] + [_inclus(e["modele"])]}, ctx)
        r["epreuve"] = {"reussie": x["conforme"], "raisons": x["raisons"][:5], "cas": len(cas(e["modele"]))}
        if not x["conforme"]:
            r = {**r, "voie": "CONSTRUIRE", "ecartees": [*r["ecartees"], {"voie": "REUTILISER", "outil": r["outils"][0], "manque": ["L_EPREUVE_ECHOUE", *x["raisons"][:3]]}], "outils": []}
        else:
            r["source"] = src
    r["construire"] = r["voie"] in ("CONSTRUIRE", "COMPOSER", "EVOLUER", "ADAPTER")
    return {"conforme": True, "raisons": [], "sortie": r}


def _inclus(m: dict) -> dict:
    """L'outil disponible peut en savoir plus que le besoin : on vérifie que les fiches et indicateurs demandés sont rendus à l'identique."""
    es, base = m["entites"], [{"op": "creer", "entite": n, "donnees": m["exemples"][n]} for n in _ordre(m)]
    plein = {n: {m["exemples"][n][e["cle"]]: {**m["exemples"][n], **({"etat": e["etats"][0]} if e.get("etats") else {})}} for n, e in es.items()}
    return {"nom": "fiches-et-indicateurs-demandes", "expression": f"(lambda r: [{{n: r['etat'][n] for n in {sorted(es)!r}}}, r['refus'], {{i: v for i, v in indicateurs(r['etat']).items() if i in {sorted(m.get('indicateurs') or {})!r}}}])(appliquer(initial(), {base!r}))", "attendu": [plein, [], _attendu(m, plein)]}


FONCTIONS = {"construction.choisir": etape}
