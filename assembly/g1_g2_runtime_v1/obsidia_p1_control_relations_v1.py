"""Relations de contrôle : trois contrats séparés, exercés sur de vrais graphes (P1-METADATA-04).

SUCCESSION immédiate : une arête écrite dans la source ; jamais déduite.
ATTEIGNABILITÉ       : il existe un chemin d'arêtes ; toujours accompagnée d'un chemin témoin.
CHEMIN               : une suite précise d'arêtes, vérifiée arête par arête.
Aucune des trois ne dit que le code a été exécuté, ni qu'un bloc en cause un autre. La domination (toute route vers B passe par A) en est l'usage : garder un effet derrière un contrôle.
"""
from __future__ import annotations

import collections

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
    return {"controle": controle, "effet": effet, "blocs_effet": e, "non_gardes": nus, "conforme": bool(e) and not nus, "limite": "au grain du bloc ; ne prouve pas que le résultat du contrôle est respecté"}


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
