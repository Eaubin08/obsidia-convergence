"""Branchement des organes natifs (obsidia_p1_native_organs_v1) dans les chaînes GOUVERNER / OPTIMISER / CONSTRUIRE, et contre-épreuves (P1-METADATA-03).

NON SOUVERAIN. Un organe BLOQUANT qui refuse arrête la chaîne ; un organe CONSULTATIF ajoute ses signalements au dossier de relecture, rien d'autre.
Les données viennent du travail présenté à la chaîne ; le contexte complémentaire de l'exemple est synthétique et le dit.
"""
from __future__ import annotations

import ast
import json
import uuid
from pathlib import Path

import obsidia_p1_native_organs_v1 as N

GOUVERNER = ("workflow", "missions", "contrats", "pouvoirs", "constitution", "os", "remontee", "neutralite", "responsabilites", "interfaces", "offre", "conservation", "ancrage", "sigma", "attente", "reprise", "memoire",
             "evolution", "obligations", "decisions", "incidents", "preuves", "capacite")       # les six derniers n'agissent que si le contexte fournit la matière (obsidia_p1_governance_depth_v1)
OPTIMISER = ("mesure", "composition", "gouvernee", "conservation", "sigma", "attente", "reprise")
CONSTRUIRE_AVANT = ("traduction", "composition", "workflow", "contrats", "constitution")
CONSTRUIRE_APRES = ("gouvernee", "responsabilites", "sigma", "attente", "reprise", "memoire")
INACTIF = 'raise NotImplementedError("cible de laboratoire")\n'


def contexte(chemin: Path | None = None) -> dict:
    return json.loads(Path(chemin or N.CONTEXTE).read_text(encoding="utf-8"))


def _travail(ctx: dict, *a) -> dict:
    t = N.unite_de_travail(*a)
    if ctx.get("apres_travail"):                                           # contre-épreuves : altération réelle du dépôt de laboratoire
        ctx["apres_travail"](t)
    return t


def _faits(etapes: list[dict]) -> str:
    return "PASS" if all(e.get("conforme", True) for e in etapes) else "FAIL"


def _suite(etapes, *, veut, travail, sujet, contrat, objectif, base, ctx, session, tests, touches, manques, relations, precedent) -> None:
    """Fin commune des trois chaînes : Sigma observe les faits réunis, le travail est suspendu, le point de reprise et la mémoire sont écrits."""
    if veut("sigma"):
        etapes.append(N.sigma_consultatif(N.etat_sigma(session=session, objectif=objectif, manifeste=N._sha(sujet), perimetre=[travail["cible"]] if travail else [], touches=touches, tests=tests, portes=_faits(etapes), travail=travail, manques=manques)))
    if veut("attente"):
        etapes.append(N.suspendre_et_reprendre(travail, "Autorisez-vous la suite de : " + objectif + " ?", ["dossier:" + N._sha(sujet)[:16]]))
    if veut("reprise"):
        etapes.append(N.point_de_reprise(contrat, {e["etape"]: e["statut"] for e in etapes}, sujet, base))
        if precedent:
            etapes.append(N.point_de_reprise(contrat, None, sujet, base, precedent))
    if veut("memoire"):
        etapes.append(N.memoire_fractale(session, relations, base, ctx.get("apres_persistance")))


# ───────────── GOUVERNER ─────────────
def gouverner(org: dict, *, ctx: dict, base: Path, at: str, manques: list[str], choix=None, precedent: dict | None = None, travail: dict | None = None) -> list[dict]:
    veut = lambda n: n in (choix or GOUVERNER)  # noqa: E731
    ac, mi, et = org["actor_assignment_extension"], org["mission_extension"], []
    indisponibles = sorted({o["resource_ref"] for o in mi["resource_observations"] if "UNAVAILABLE" in str(o.get("status"))})
    contrats = [N.contrat_mission(m["mission_ref"], str(m["objective_ref"]), m["task_refs"], m["resource_refs"], m.get("provenance_refs") or m["evidence_refs"], (m["candidate_actor_refs"] or ["agent:aucun"])[0], m.get("effect_policy", "NO_CLIENT_REAL_EFFECT")) for m in mi["missions"]]
    demandes = {m["mission_ref"]: sorted({r for t in mi["tasks"] if t["mission_ref"] == m["mission_ref"] for r in t["resource_refs"]}) for m in mi["missions"]}
    if veut("workflow"):
        et.append(N.workflow_organisation(org, base))
    if veut("missions"):
        e, _ = N.dossiers_missions(org, at)
        et.append(e)
        manques = manques + ["TACHES_BLOQUEES:" + k for k in e["taches_bloquees"]]
    if veut("contrats"):
        et += N.contrats_et_ressources(contrats, indisponibles, demandes)
    if veut("pouvoirs"):
        et += N.pouvoirs(ctx, org)
    if veut("constitution"):
        et.append(N.constitution(ctx, "operation:gouverner"))
    if veut("os"):
        et.append(N.couches_os(ctx))
    if veut("remontee"):
        et.append(N.remontee_externe(ctx))
    if veut("neutralite"):
        et.append(N.neutralite(ctx))
    if veut("responsabilites"):
        et.append(N.responsabilites([{"actor_ref": a["actor_ref"], "causal_role": ",".join(a["responsibility_refs"]) or a["function_ref"], "evidence_refs": a["evidence_refs"]} for a in ac["assignments"]]))
    if veut("interfaces"):
        et.append(N.interface_gouvernee(ctx.get("racine_interfaces") or N.RUNTIME))
    if veut("offre"):
        et.append(N.offre(ctx["offre"]))
    if veut("conservation"):
        et.append(N.conservation(ctx["sources_protegees"], N.REPO))
    if veut("ancrage") and ctx.get("temoin"):
        et.append(N.ancrage(ctx["temoin"], N._sha(org), ctx["temoin"]["compteur_local"]))
    if any(ctx.get(k) for k in ("periode_precedente", "decisions_internes", "departs", "incidents", "capacite")):
        import obsidia_p1_governance_depth_v1 as D
        et += D.durer(org, ctx=ctx, base=base, at=at, veut=veut)
    if travail is None and (veut("sigma") or veut("attente")):
        travail = _travail(ctx, base, "gouverner-" + uuid.uuid4().hex[:8], "gouverner l'organisation", "organisation.json", json.dumps(org, sort_keys=True))
    preuves = {m["mission_ref"]: (m["evidence_refs"] or ["evidence:aucune"])[0] for m in mi["missions"]}
    _suite(et, veut=veut, travail=travail, sujet=org, contrat=contrats[0] if contrats else {}, objectif="gouverner l'organisation", base=base, ctx=ctx, session="gouverner-" + N._sha(org)[:12], tests=_faits(et), touches=[], manques=manques,
           relations=[f"{d['from_task_ref']},{d['to_task_ref']},DIRECT,STRONG,{preuves[d['mission_ref']]}" for d in mi["dependencies"]] or [f"{mi['missions'][0]['mission_ref']},{mi['organization_id']},DIRECT,STRONG,{preuves[mi['missions'][0]['mission_ref']]}"], precedent=precedent)
    return et


# ───────────── OPTIMISER : mesures réelles, confinées ─────────────
_BANC = '''
import sys as _s, time as _t, tracemalloc as _m
_SOURCES = %r
_CAS = %r
def _espace(src):
    d = {"__name__": "candidat"}
    exec(compile(src, "candidat", "exec"), d)
    return d
def p1_mesurer(tours=31, cible_ns=4000000):
    e = [_espace(s) for s in _SOURCES]
    c = [compile(x, "cas", "eval") for x in _CAS]
    def passe(d):
        for x in c:
            eval(x, d)
    identiques = [repr(eval(x, e[0])) for x in c] == [repr(eval(x, e[1])) for x in c]
    n = 1
    while True:
        a = _t.perf_counter_ns()
        for _ in range(n): passe(e[0])
        if _t.perf_counter_ns() - a >= cible_ns or n >= 1 << 20: break
        n *= 2
    durees = [[], []]
    for i in range(tours):
        for k in ((0, 1) if i %% 2 == 0 else (1, 0)):
            a = _t.perf_counter_ns()
            for _ in range(n): passe(e[k])
            durees[k].append((_t.perf_counter_ns() - a) / n)
    memoire = []
    for d in e:
        passe(d); _m.start(); passe(d); memoire.append(_m.get_traced_memory()[1]); _m.stop()
    pas = []
    for d in e:
        compte = [0]
        def suivre(f, quoi, arg):
            f.f_trace_opcodes = True
            if quoi == "opcode": compte[0] += 1
            return suivre
        for _ in range(2):                                             # le premier passage active le suivi des opérations ; seul le second est compté
            compte[0] = 0
            _s.settrace(suivre); passe(d); _s.settrace(None)
        pas.append(compte[0])
    return {"identiques": identiques, "repetitions": n, "durees_ns": durees, "memoire_octets": memoire, "instructions_executees": pas}
'''


def complexite(source: str) -> int:
    """Complexité cyclomatique : un point par branche, boucle, garde ou opérateur booléen."""
    b = (ast.If, ast.For, ast.While, ast.IfExp, ast.ExceptHandler, ast.comprehension, ast.Assert)
    t = ast.parse(source)
    return sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(t)) + sum(isinstance(n, b) for n in ast.walk(t)) + sum(len(n.values) - 1 for n in ast.walk(t) if isinstance(n, ast.BoolOp))


def _verdict(a: float, b: float, seuil: float, victoires: float | None = None) -> str:
    if b <= a * (1 - seuil) and (victoires is None or victoires >= 0.9):
        return "AMELIORATION_MESUREE"
    if b >= a * (1 + seuil) and (victoires is None or victoires <= 0.1):
        return "REGRESSION_MESUREE"
    return "NON_CONCLUANT"


def mesurer(avant: str, apres: str, cas: list, tester, exiger: str | None = None) -> dict:
    """Durée, pic de mémoire et instructions exécutées des deux versions sur les mêmes cas, dans le bac à sable confiné. La taille du code n'entre dans aucun verdict de vitesse."""
    from statistics import median
    dims = {"complexite": {"avant": complexite(avant), "apres": complexite(apres)}}
    dims["complexite"]["verdict"] = _verdict(dims["complexite"]["avant"], dims["complexite"]["apres"], 1e-9)
    raisons = []
    expr = [c["expression"] for c in cas or [] if "attendu" in c]
    if expr and tester:
        r = tester(_BANC % ([avant, apres], expr), [{"nom": "banc", "expression": "p1_mesurer()", "attendu": None}])
        detail = (r.get("results") or [{}])[0].get("detail", "")
        if " OBTENU " in detail:
            m = json.loads(detail.split(" OBTENU ", 1)[1])
            a, b = m["durees_ns"]
            victoires = sum(y < x for x, y in zip(a, b)) / len(a)
            dims["duree"] = {"avant": round(median(a)), "apres": round(median(b)), "unite": "ns par passage de tous les cas (médiane)", "tours": len(a), "tours_gagnes": round(victoires, 2), "verdict": _verdict(median(a), median(b), 0.03, victoires)}
            dims["memoire"] = {"avant": m["memoire_octets"][0], "apres": m["memoire_octets"][1], "unite": "octets (pic alloué)", "verdict": _verdict(*m["memoire_octets"], 0.05)}
            dims["instructions_executees"] = {"avant": m["instructions_executees"][0], "apres": m["instructions_executees"][1], "unite": "opérations de la machine virtuelle", "verdict": _verdict(*m["instructions_executees"], 1e-9)}
            if min(m["instructions_executees"]) <= 0:
                dims["instructions_executees"]["verdict"] = "NON_MESURE"
            if not m["identiques"]:
                raisons.append("RESULTATS_DIFFERENTS_SUR_LES_CAS")
        else:
            raisons.append("BANC_SANS_RESULTAT:" + str(r.get("status")) + ":" + str(r.get("load_error") or detail or r.get("stderr") or "")[:160])
    else:
        raisons.append("DUREE_ET_MEMOIRE_NON_MESUREES:cas confinés requis")
    if exiger and dims.get(exiger, {}).get("verdict") != "AMELIORATION_MESUREE":
        raisons.append(f"GAIN_EXIGE_NON_DEMONTRE:{exiger}={dims.get(exiger, {}).get('verdict', 'NON_MESURE')}")
    bloque = any(x.startswith(("RESULTATS", "GAIN", "BANC")) for x in raisons)
    return N._e("MESURER L'EXECUTION", "REFUS" if bloque else " · ".join(f"{k} {v['verdict']}" for k, v in dims.items()), "bac à sable confiné + bilan BUILD08", "run_sandbox_tests", not bloque, "BLOQUANTE" if exiger or bloque else "CONSULTATIVE",
                mesures=dims, raisons=raisons, signalements=[f"{k}:{v['verdict']}" for k, v in dims.items() if v["verdict"] == "REGRESSION_MESUREE"], limite="valable pour ces cas, sur ce poste ; pas une garantie générale")


def optimiser(avant: str, apres: str, *, objectif: str, cas, tester, exiger, ctx: dict, base: Path, porte: dict, tests: str, choix=None, precedent=None) -> list[dict]:
    veut = lambda n: n in (choix or OPTIMISER)  # noqa: E731
    et, nom, cible = [], "optimiser-" + uuid.uuid4().hex[:8], "periphery/agents/p1_lab_optimise.py"
    if veut("mesure"):
        et.append(mesurer(avant, apres, cas, tester, exiger))
    if veut("composition"):
        et.append(N.composition(apres))
    travail = _travail(ctx, base, nom, objectif, cible, avant) if any(map(veut, ("gouvernee", "sigma", "attente"))) else None
    if veut("gouvernee"):
        et += N.preparation_gouvernee(travail, apres, objectif, porte)
    if veut("conservation"):
        et.append(N.conservation(ctx["sources_protegees"], N.REPO))
    sujet = [avant, apres]
    _suite(et, veut=veut, travail=travail, sujet=sujet, contrat=N.contrat_mission("mission:" + nom[:9] + "-" + N._sha(sujet)[:8], objectif, [cible], ["bac-a-sable:wsl"], ["p1:avant", "p1:apres"]), objectif=objectif, base=base, ctx=ctx, session="optimiser-" + N._sha(sujet)[:12],
           tests=tests, touches=[], manques=[s for e in et if e["influence"] == "CONSULTATIVE" for s in e.get("signalements", [])], relations=["p1:apres,p1:avant,DIRECT,STRONG,evidence:" + N._sha(sujet)[:12]], precedent=precedent)
    return et


# ───────────── CONSTRUIRE ─────────────
ETAPES_CONSTRUCTION = (("traduire", ()), ("composer", ("traduire",)), ("construire", ("composer",)), ("qualifier", ("construire",)), ("relire", ("qualifier",)))


def _contrat_construction(besoin: dict) -> dict:
    return N.contrat_mission("mission:construire-" + besoin["nom"], besoin["objectif"], [besoin["cible"]], besoin.get("ressources", ["bac-a-sable:wsl"]), besoin.get("sources", ["p1:besoin"]))


def construire_avant(besoin: dict, *, ctx: dict, base: Path, choix=None) -> list[dict]:
    """Avant toute construction : un refus ici empêche Obsidure d'être sollicité."""
    veut = lambda n: n in (choix or CONSTRUIRE_AVANT)  # noqa: E731
    et = []
    if veut("traduction") and besoin.get("traduction_domaine"):
        t = besoin["traduction_domaine"]
        et.append(N.traduction_produit(t["demande"], t["contrat"], t["contexte"]))
    if veut("composition"):
        et.append(N.composition(besoin["source"], besoin.get("representation_cible", "IR_VALUE")))
    if veut("workflow"):
        plan = besoin.get("workflow") or [[n, list(d)] for n, d in ETAPES_CONSTRUCTION]
        et.append(N.workflow("construire:" + besoin["nom"], [{"id": n, "label": n, "assignment_state": "DECLARED"} for n, _ in plan], [(d, n) for n, ds in plan for d in ds], base))
    if veut("contrats"):
        c = _contrat_construction(besoin)
        et += N.contrats_et_ressources([c], besoin.get("ressources_indisponibles", []), {c["mission_id"]: c["resources"]})
    if veut("constitution"):
        et.append(N.constitution({"dispositions": besoin.get("dispositions", ctx["dispositions"])}, "operation:construire"))
    return et


def construire_apres(besoin: dict, *, ctx: dict, base: Path, porte: dict, preparation: dict, choix=None, precedent=None, apres_preparation=None) -> list[dict]:
    veut = lambda n: n in (choix or CONSTRUIRE_APRES)  # noqa: E731
    et, nom = [], "construire-" + uuid.uuid4().hex[:8]
    travail = _travail(ctx, base, nom, besoin["objectif"], besoin["cible"], INACTIF) if any(map(veut, ("gouvernee", "sigma", "attente"))) else None
    if veut("gouvernee"):
        et += N.preparation_gouvernee(travail, besoin["source"], besoin["objectif"], porte, apres_preparation=apres_preparation, couche=besoin.get("couche", "OS0"))
    if veut("responsabilites"):
        et.append(N.responsabilites([{"actor_ref": "p1:obsidure", "causal_role": "CANDIDATE_BUILDER", "evidence_refs": ["candidate:" + str(preparation.get("candidate_sha256"))]},
                                     {"actor_ref": "p1:bac-a-sable", "causal_role": "TEST_EXECUTOR", "evidence_refs": ["tests:" + str(preparation.get("bac_a_sable"))]}]))
    _suite(et, veut=veut, travail=travail, sujet=besoin, contrat=_contrat_construction(besoin), objectif=besoin["objectif"], base=base, ctx=ctx, session="construire-" + N._sha(besoin)[:12], tests="PASS" if preparation.get("bac_a_sable") == "ALL_PASS" else "FAIL",
           touches=[], manques=[], relations=[f"p1:candidat,p1:besoin,DIRECT,STRONG,evidence:{str(preparation.get('candidate_sha256'))[:16]}"], precedent=precedent)
    return et
