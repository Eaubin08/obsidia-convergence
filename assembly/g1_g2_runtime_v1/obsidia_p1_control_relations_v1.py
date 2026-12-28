"""Relations de contrôle : trois contrats séparés, exercés sur de vrais graphes (P1-METADATA-04).

SUCCESSION immédiate : une arête écrite dans la source ; jamais déduite.
ATTEIGNABILITÉ       : il existe un chemin d'arêtes ; toujours accompagnée d'un chemin témoin.
CHEMIN               : une suite précise d'arêtes, vérifiée arête par arête.
Aucune des trois ne dit que le code a été exécuté, ni qu'un bloc en cause un autre. La domination (toute route vers B passe par A) en est l'usage : garder un effet derrière un contrôle.
"""
from __future__ import annotations

import collections
import re
from pathlib import Path

import obsidia_ir_candidate_grammar_v1 as G
import obsidia_ir_relation_algebra_candidate_v1 as A

CONTRATS = {
    "SUCCESSION": {"transitive": False, "deduite": False, "preuve": "l'arête elle-même", "usages": "adaptateurs LLVM, WebAssembly et analyse de code ; grammaire candidate"},
    "ATTEIGNABILITE": {"transitive": True, "deduite": True, "preuve": "un chemin témoin complet", "usages": "algèbre de relations, code mort, domination"},
    "CHEMIN": {"transitive": False, "deduite": False, "preuve": "chaque arête, dans l'ordre", "usages": "relecture d'un parcours, comparaison avec une trace"}}


def graphe(projection: dict, fonction: str) -> dict:
    """Blocs et successions immédiates d'une fonction, lus dans la projection (textuelle)."""
    corps = projection["native_output"]
    noeuds = {n["node_id"]: n for n in corps["nodes"]}
    blocs = {n["payload"]["label"]: n for n in corps["nodes"] if n["payload"].get("structure") == "LLVM_BASIC_BLOCK" and n["payload"]["function"] == fonction}
    if not blocs:
        raise ValueError("FONCTION_ABSENTE")
    dans = {r["from_node"]: noeuds[r["to_node"]]["payload"]["label"] for r in corps["relations"] if r["relation"] == "CONTAINED_IN_BASIC_BLOCK_CANDIDATE" and noeuds[r["to_node"]]["payload"]["function"] == fonction}
    aretes = sorted({(dans[r["from_node"]], r["to_label"]["label"], noeuds[r["from_node"]]["source_ref"]) for r in corps["relations"] if r["relation"] == "CONTROL_FLOW_SUCCESSOR_CANDIDATE" and r["to_label"]["function"] == fonction})
    inconnus = sorted({b for _, b, _ in aretes} - set(blocs))
    if inconnus:
        raise ValueError("CIBLE_DE_BRANCHEMENT_INCONNUE:" + ",".join(inconnus))
    # une première étiquette explicite nomme le bloc d'entrée : le bloc « entry » implicite est alors vide et sans successeur
    entree = next(iter(blocs))
    if entree == "entry" and len(blocs) > 1 and "entry" not in dans.values():
        blocs.pop("entry")
        entree = next(iter(blocs))
    appels = collections.defaultdict(list)
    for k, b in dans.items():
        if noeuds[k]["primitive"] == "CALL":
            appels[noeuds[k]["payload"]["callee"]].append(b)
    return {"fonction": fonction, "entree": entree, "blocs": list(blocs), "successions": [{"de": a, "vers": b, "preuve": p} for a, b, p in aretes], "appels": {str(k): sorted(set(v)) for k, v in appels.items()}}


_TERMINAISONS = ("ret", "br", "switch", "invoke", "unreachable", "resume")
_NON_LUES = ("indirectbr", "callbr", "catchswitch", "catchret", "cleanupret")


def _lire_terminaisons(texte: str, fonction: str) -> tuple[set, dict, dict]:
    """Arêtes écrites par CHAQUE terminaison, y compris les `switch` et `invoke` sur plusieurs lignes ; appels faits par `invoke` ; prédécesseurs que LLVM a écrits en commentaire."""
    aretes, appels, preds, fins, bloc, dedans, tampon, debut = set(), {}, {}, {}, None, False, "", 0
    for no, ligne in enumerate(texte.splitlines(), 1):
        if not dedans:
            m = re.match(r"\s*define\b.*?@([^ (]+)\s*\(", ligne)
            dedans, bloc = bool(m and m.group(1) == fonction), "entry"
            continue
        if re.match(r"\s*}\s*$", ligne):
            break
        m = re.match(r"^([A-Za-z0-9$._][\w$.-]*):\s*(?:;(.*))?$", ligne.strip())
        if m:
            bloc = m.group(1)
            if m.group(2) and "preds =" in m.group(2):
                preds[bloc] = set(re.findall(r"%([-\w.$]+)", m.group(2)))
            fins.setdefault(bloc, None)
            continue
        x = ligne.split(";")[0].strip()
        if not x:
            continue
        if tampon:
            x, no = tampon + " " + x, debut
        op = re.sub(r"^%[-\w.$]+\s*=\s*", "", x).split(" ")[0]
        if (op == "switch" and "]" not in x) or (op == "invoke" and " unwind label " not in x):
            tampon, debut = x, no
            continue
        tampon = ""
        if op in _NON_LUES:
            raise ValueError("TERMINAISON_NON_PRISE_EN_CHARGE:" + op)
        if op in _TERMINAISONS:
            fins[bloc] = op
            aretes |= {(bloc, c, f"p1:terminaison#line:{no}") for c in re.findall(r"label\s+%([-\w.$]+)", x)}
            if op == "invoke":
                c = re.search(r"@([^ (]+)\s*\(", x)
                appels.setdefault(c.group(1) if c else "None", set()).add(bloc)
    if tampon or any(f is None for f in fins.values()):
        raise ValueError("BLOC_SANS_TERMINAISON:" + ",".join(sorted(b for b, f in fins.items() if f is None)))
    return aretes, appels, preds


def lire(texte: str, fonction: str) -> dict:
    """Graphe COMPLET : la projection historique, puis ce qu'elle ne lit pas (cas d'un `switch` sur plusieurs lignes, `invoke`). Chaque ajout est nommé. Fermé par défaut."""
    import obsidia_p1_llvm_text_projection_v1 as L
    g = graphe(L.projeter(texte), fonction)
    aretes, appels, preds = _lire_terminaisons(texte, fonction)
    vues, lues = {(s["de"], s["vers"]) for s in g["successions"]}, {(a, b) for a, b, _ in aretes}
    if vues - lues:
        raise ValueError("LECTURES_DIVERGENTES:" + str(sorted(vues - lues)))
    if {b for _, b in lues} - set(g["blocs"]):
        raise ValueError("CIBLE_DE_BRANCHEMENT_INCONNUE")
    ecrits = {(a, b) for b, xs in preds.items() for a in xs}
    if preds and ecrits != lues:
        raise ValueError("PREDECESSEURS_DIVERGENTS:" + str(sorted(ecrits ^ lues)))
    g["successions"] = sorted(g["successions"] + [{"de": a, "vers": b, "preuve": p} for a, b, p in {(a, b): (a, b, p) for a, b, p in sorted(aretes) if (a, b) not in vues}.values()], key=lambda s: (s["de"], s["vers"]))
    for f, bs in appels.items():
        g["appels"][f] = sorted({*g["appels"].get(f, []), *bs})
    return {**g, "complet": True, "aretes_non_lues_par_la_projection_historique": sorted(map(list, lues - vues)), "appels_non_lus_par_la_projection_historique": {f: sorted(b) for f, b in appels.items()}, "confirme_par_les_predecesseurs_llvm": bool(preds)}


def _voisins(g: dict) -> dict:
    v = collections.defaultdict(list)
    for s in g["successions"]:
        v[s["de"]].append((s["vers"], s["preuve"]))
    return v


def succession(g: dict, a: str, b: str) -> dict:
    p = [s["preuve"] for s in g["successions"] if (s["de"], s["vers"]) == (a, b)]
    return {"relation": "SUCCESSION", "vraie": bool(p), "preuves": p, "executee": None, "causale": False}


def atteignabilite(g: dict, a: str, b: str, *, sans: str | None = None) -> dict:
    """Au moins une arête. `sans` : bloc interdit de passage."""
    v, file, pere = _voisins(g), collections.deque([a] if a != sans else []), {}
    while file:
        x = file.popleft()
        for y, p in v[x]:
            if y != sans and y not in pere:
                pere[y] = (x, p)
                file.append(y)
    if b not in pere:
        return {"relation": "ATTEIGNABILITE", "vraie": False, "temoin": [], "preuves": [], "executee": None, "causale": False}
    route, preuves, x = [b], [], b
    while True:
        x, p = pere[x]
        route.append(x)
        preuves.append(p)
        if x == a:
            break
    return {"relation": "ATTEIGNABILITE", "vraie": True, "temoin": route[::-1], "preuves": preuves[::-1], "executee": None, "causale": False}


def chemin(g: dict, blocs: list[str]) -> dict:
    pas = [succession(g, a, b) for a, b in zip(blocs, blocs[1:])]
    rupture = next((f"{blocs[i]}→{blocs[i + 1]}" for i, x in enumerate(pas) if not x["vraie"]), None)
    return {"relation": "CHEMIN", "vraie": len(blocs) > 1 and rupture is None, "rupture": rupture, "preuves": [x["preuves"][0] for x in pas if x["vraie"]], "executee": None, "causale": False}


def domine(g: dict, garde: str, cible: str) -> bool | None:
    """Toute route de l'entrée vers `cible` passe-t-elle par `garde` ? None : la cible n'est jamais atteinte."""
    e = g["entree"]
    if cible != e and not atteignabilite(g, e, cible)["vraie"]:
        return None
    return garde in (e, cible) or (cible != e and not atteignabilite(g, e, cible, sans=garde)["vraie"])


def garantie_gardee(g: dict, controle: str, effet: str) -> dict:
    """Chaque appel de `effet` est-il derrière un appel de `controle` ? Structure seulement : le résultat du contrôle n'est pas interprété."""
    c, e = g["appels"].get(controle, []), g["appels"].get(effet, [])
    nus = [b for b in e if (d := [domine(g, x, b) for x in c]) and not any(d) and None not in d] if c else list(e)
    inatteints = [b for b in e if domine(g, g["entree"], b) is None]
    douteux = inatteints if not g.get("complet") else []                     # un bloc jugé inatteignable sur un graphe peut-être incomplet n'est pas un bloc gardé
    return {"controle": controle, "effet": effet, "blocs_effet": e, "non_gardes": nus, "inatteignables": inatteints, "indecis": douteux, "conforme": bool(e) and not nus and not douteux, "limite": "au grain du bloc ; ne prouve pas que le résultat du contrôle est respecté"}


def accord_avec_l_algebre(g: dict) -> dict:
    """Pour chaque paire d'arêtes contiguës : l'algèbre native conclut-elle à l'atteignabilité (jamais à une succession), comme ici ?"""
    t = {b: G.Term(G.Identity("cfg", b), "FLOW", G.TermSort.OPERATION, G.Epistemic.DECLARED_NOT_EXECUTED, "f") for b in g["blocs"]}
    termes = {x.identity.qualified_id: x for x in t.values()}

    def r(s):
        return G.Relation(t[s["de"]].identity.qualified_id, t[s["vers"]].identity.qualified_id, G.RelationKind.CONTROL_SUCCESSOR, G.Epistemic.DECLARED_NOT_EXECUTED, (s["preuve"],))
    paires, ecarts = 0, []
    for a in g["successions"]:
        for b in g["successions"]:
            if a["vers"] == b["de"]:
                paires += 1
                d = A.compose_relations(r(a), r(b), termes)
                if d.derived_kind != "CONTROL_REACHABILITY_CANDIDATE" or d.result_kind is not None or d.causal_claim or not atteignabilite(g, a["de"], b["vers"])["vraie"]:
                    ecarts.append([a["de"], a["vers"], b["vers"]])
    return {"paires": paires, "ecarts": ecarts, "conforme": paires > 0 and not ecarts}


EXEMPLE = '''define i32 @payer(i32 %m) {
entry:
  %ok = call i1 @verifier(i32 %m)
  br i1 %ok, label %appliquer, label %refuser
appliquer:
  %r = call i32 @effet(i32 %m)
  br label %fin
refuser:
  br label %fin
fin:
  %v = phi i32 [ %r, %appliquer ], [ 0, %refuser ]
  ret i32 %v
mort:
  br label %fin
}
'''


def etude(texte: str = EXEMPLE, fonction: str = "payer") -> dict:
    import obsidia_p1_llvm_text_projection_v1 as L
    g = graphe(L.projeter(texte), fonction)
    contourne = graphe(L.projeter(texte.replace("refuser:\n  br", "refuser:\n  %x = call i32 @effet(i32 0)\n  br").replace("%ok = call i1 @verifier(i32 %m)", "%ok = icmp eq i32 %m, 0").replace("%r = call", "%c = call i1 @verifier(i32 %m)\n  %r = call")), fonction)
    essais = {"entree_vers_fin_n_est_pas_immediat": not succession(g, "entry", "fin")["vraie"], "entree_atteint_fin": atteignabilite(g, "entry", "fin")["vraie"] and len(atteignabilite(g, "entry", "fin")["preuves"]) == 2,
              "chemin_verifie": chemin(g, ["entry", "appliquer", "fin"])["vraie"], "chemin_rompu_refuse": chemin(g, ["entry", "fin"])["rupture"] == "entry→fin", "sans_boucle_pas_de_retour": not atteignabilite(g, "fin", "entry")["vraie"],
              "code_mort_reconnu": domine(g, "entry", "mort") is None, "branche_ne_domine_pas_la_fin": domine(g, "appliquer", "fin") is False, "effet_garde": garantie_gardee(g, "verifier", "effet")["conforme"], "effet_contourne_detecte": garantie_gardee(contourne, "verifier", "effet")["non_gardes"] == ["refuser"],
              "accord_algebre_native": accord_avec_l_algebre(g)["conforme"]}
    return {"schema": "P1_METADATA_04_CONTROL_RELATIONS_V1", "contrats": CONTRATS, "graphe": g, "controles": essais, "conforme": all(essais.values()), "registre_historique": "divergence conservée ouverte : un contrat différent n'est pas un remplacement"}


DOSSIER_LLVM = Path(__file__).resolve().parents[2] / "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_05/RELATIONS_LLVM"
# fonction → l'effet est-il gardé par le contrôle ? (lu dans programmes.cpp, avant tout calcul)
ATTENDUS = {"garde": True, "contourne": False, "cas_multiples": False, "cas_gardes": True, "irreductible": False, "exceptions": True, "imbrique": True}
USAGES = {"SUCCESSION": "adapter ou relire une source : la prochaine instruction possible. Ne jamais l'obtenir par composition.",
          "ATTEIGNABILITE": "code mort, propagation d'un risque. Un « non » n'est valable que sur un graphe complet.",
          "CHEMIN": "rejouer une trace ou un scénario précis, arête par arête.", "DOMINATION": "garantir qu'un contrôle précède toujours un effet. Seule relation à employer pour une garantie."}


def domination_llvm(texte: str) -> dict:
    """Arbre de domination imprimé par `opt -passes=print<domtree>` : {fonction: {bloc: dominateurs}}."""
    out, pile, f = {}, [], None
    for l in texte.splitlines():
        if l.startswith("DominatorTree for function: "):
            f, pile = out.setdefault(l.split(": ", 1)[1].strip(), {}), []
        elif m := re.match(r"\s*\[(\d+)\] %([-\w.$]+) ", l):
            nom = "entry" if m.group(1) == "1" and m.group(2).isdigit() else m.group(2)      # bloc d'entrée sans étiquette : LLVM le numérote, la projection le nomme « entry »
            pile = [*pile[:int(m.group(1)) - 1], nom]
            f[nom] = set(pile)
    return out


def etude_reelle(dossier: Path = DOSSIER_LLVM) -> dict:
    """Programmes compilés par clang (O0, O1) ; `domine` confronté, paire par paire, au calcul indépendant de LLVM."""
    out, paires, ecarts, verdicts = [], 0, [], {}
    for o in ("O0", "O1"):
        texte, arbre = (dossier / f"programmes_{o}.ll").read_text(encoding="utf-8"), domination_llvm((dossier / f"domination_{o}.txt").read_text(encoding="utf-8"))
        for f, dom in arbre.items():
            g = lire(texte, f)
            for a in g["blocs"]:
                for b in g["blocs"]:
                    paires += 1
                    if domine(g, a, b) != (a in dom[b] if b in dom else None):
                        ecarts.append([o, f, a, b])
            k = garantie_gardee(g, "verifier", "effet")
            if f in ATTENDUS:                                                # les fonctions ajoutées par clang sont comparées à LLVM, sans verdict de garde
                verdicts[f"{o}:{f}"] = k["conforme"]
            out.append({"optimisation": o, "fonction": f, "blocs": len(g["blocs"]), "successions": len(g["successions"]), "oubliees_par_l_historique": len(g["aretes_non_lues_par_la_projection_historique"]), "gardee": k["conforme"], "non_gardes": k["non_gardes"], "algebre": accord_avec_l_algebre(g)["conforme"] if len(g["blocs"]) > 2 else None})
    bons = all(verdicts[k] is ATTENDUS[k.split(":")[1]] for k in verdicts)
    return {"schema": "P1_METADATA_05_CONTROL_RELATIONS_V1", "usages": USAGES, "fonctions": out, "paires_confrontees_a_llvm": paires, "ecarts": ecarts, "verdicts_attendus": bons, "conforme": paires > 0 and not ecarts and bons and all(x["algebre"] is not False for x in out),
            "defaut_corrige": "la projection historique ne lit ni les cas d'un `switch` sur plusieurs lignes, ni les `invoke` ; sur ces graphes incomplets, un effet pouvait passer pour inatteignable, donc pour gardé", "limite": "sept programmes, deux niveaux d'optimisation ; structure seulement, rien n'est exécuté"}
