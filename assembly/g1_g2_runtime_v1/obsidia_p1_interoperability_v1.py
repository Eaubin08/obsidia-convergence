"""P1-FUNCTIONAL-03 : les clients MCP et HTTP existants, raccordés aux missions, et ce qu'une organisation doit pouvoir lire d'un logiciel extérieur.

Aucun client nouveau : `connecteur.appeler` emploie ceux de la console. Lecture seule, boucle locale ou sous-processus du dépôt, opération DÉCLARÉE par le logiciel lui-même.
Un connecteur se tient d'un mandat natif (`mandat:connecteur:<nom>`), relu avant chaque appel. Présence, disponibilité, invocation, résultat et consommation sont cinq faits distincts.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import obsidia_p1_business_domains_v1 as MD
import obsidia_p1_native_organs_v1 as N

RUNTIME = Path(__file__).resolve().parent
LABO = "apps/p1_governance_console/tests/lab_business_server_v1.py"
CONNECTEURS = {"labo-http": {"genre": "HTTP", "nature": "SYNTHETIQUE", "entete": "X-Lab-Key", "cle": "P1-LAB-ONLY"}, "labo-mcp": {"genre": "MCP", "nature": "SYNTHETIQUE", "script": LABO, "arguments": ["--mcp"]},
               "ancien-mcp": {"genre": "MCP", "nature": "SYNTHETIQUE", "script": "apps/p1_governance_console/tests/lab_mcp_server_v15.py", "arguments": []}}


class ConnecteurRefuse(ValueError):
    pass


def droits(org: dict, at: str, t: dict) -> list[str]:
    n = (t.get("entree") or {}).get("connecteur")
    if n not in CONNECTEURS:
        return [f"CONNECTEUR_INCONNU:{n}"]
    m = "mandat:connecteur:" + n
    return [] if MD.mandat(org, at, m, t["acteur"], t.get("delegation")) else [f"MANDAT_METIER_ABSENT:{t['acteur']}:{m}"]


def _http(c: dict, e: dict) -> tuple[list[dict], object]:
    from urllib.parse import urlparse

    from apps.p1_governance_console.adapters import api_client_v15 as A
    a = e.get("adresse") or ""
    if urlparse(a).hostname != "127.0.0.1":
        raise ConnecteurRefuse("DESTINATION_HORS_BOUCLE_LOCALE")
    s = A.execute_real_http_request(a, "/openapi.json")
    if not s["ok"]:
        raise ConnecteurRefuse("INDISPONIBLE:" + str(s["error"]))
    d = A.parse_openapi_spec(json.dumps(s["body_preview"]))
    ops = [{"nom": o["operation_id"], "lecture": o["method"] == "GET", "chemin": o["path"]} for o in d["operations"]]
    o = _choisir(ops, e["operation"])
    r = A.execute_real_http_request(a, o["chemin"], auth_mode="api_key_header", secret_value=c["cle"], header_name=c["entete"], query_params=e.get("parametres") or None)
    if not r["ok"]:
        raise ConnecteurRefuse("INVOCATION_REFUSEE:" + str(r["error"]))
    return ops, r["body_preview"]


def _mcp(c: dict, e: dict) -> tuple[list[dict], object]:
    from apps.p1_governance_console.adapters.mcp_client_v15 import connect_and_discover_mcp
    r = connect_and_discover_mcp("stdio", args=[str(RUNTIME / c["script"]), *c["arguments"], *(["--etat", str(e["etat"])] if e.get("etat") and c["script"] == LABO else [])], call_tool_name=e["operation"], call_tool_args=e.get("parametres"))
    if r.get("error") == "TOOL_NOT_FOUND":
        raise ConnecteurRefuse("OPERATION_NON_DECLAREE:" + e["operation"])
    if not r["ok"]:
        raise ConnecteurRefuse("INDISPONIBLE:" + str(r["error"]))
    t = r["tool_call_output"]
    if t["is_error"]:
        raise ConnecteurRefuse("INVOCATION_REFUSEE:" + str(t["content"])[:160])
    v = [json.loads(x) if x[:1] in "[{" else x for x in t["content"]]
    v = v[0] if len(v) == 1 else v
    return [{"nom": x["name"], "lecture": True} for x in r["tools"]], v["lignes"] if isinstance(v, dict) and set(v) == {"lignes"} else v


def _choisir(ops: list[dict], nom: str) -> dict:
    o = next((x for x in ops if x["nom"] == nom), None)
    if o is None:
        raise ConnecteurRefuse("OPERATION_NON_DECLAREE:" + nom)
    if not o["lecture"]:
        raise ConnecteurRefuse("OPERATION_QUI_MODIFIE:" + nom + " : un effet réel relève de KX108")
    return o


def appeler(e: dict, ctx: dict) -> dict:
    MD._champs(e, ("connecteur", "operation"), ("adresse", "parametres", "etat"))
    c = CONNECTEURS[e["connecteur"]]
    if x := droits(ctx["org"], ctx["at"], {"entree": e, "acteur": ctx.get("acteur"), "delegation": ctx.get("delegation")}):
        return {"conforme": False, "raisons": x, "sortie": None}
    t0 = time.perf_counter()
    ops, v = (_http if c["genre"] == "HTTP" else _mcp)(c, e)                # pas de mise en sourdine : le client MCP a besoin d'une vraie sortie d'erreur
    return {"conforme": True, "raisons": [], "sortie": {"connecteur": e["connecteur"], "genre": c["genre"], "nature_des_donnees": c["nature"], "presence": True, "disponibilite": True, "invocation": e["operation"], "operations_declarees": sorted(x["nom"] for x in ops), "valeur": v, "lignes": len(v) if isinstance(v, list) else 1,
                                                        "valeur_sha256": N._sha(v), "latence_s": round(time.perf_counter() - t0, 4), "consommation": "établie par l'étape qui lit cette sortie, jamais ici"}}


def comparer_etats(e: dict, ctx: dict) -> dict:
    """Deux relevés → événements. Une clé en double rendrait la comparaison fausse : elle est refusée."""
    MD._champs(e, ("cle",), ("avant", "apres", "suivis"))
    a, b, k = e.get("avant") or [], e.get("apres") or [], e["cle"]
    for nom, l in (("avant", a), ("apres", b)):
        if any(k not in x for x in l) or len({x[k] for x in l}) != len(l):
            raise ConnecteurRefuse("CLE_ABSENTE_OU_EN_DOUBLE:" + nom)
    A, B = {x[k]: x for x in a}, {x[k]: x for x in b}
    ev = [{"genre": "APPARU", "cle": i, "champs": {c: [None, v] for c, v in B[i].items()}} for i in B if i not in A] + [{"genre": "DISPARU", "cle": i, "champs": {}} for i in A if i not in B]
    for i in A:
        if i in B and (d := {c: [A[i].get(c), B[i].get(c)] for c in sorted({*A[i], *B[i]}) if A[i].get(c) != B[i].get(c) and (not e.get("suivis") or c in e["suivis"])}):
            ev.append({"genre": "CHANGE", "cle": i, "champs": d})
    ev.sort(key=lambda x: (str(x["cle"]), x["genre"]))
    return {"conforme": True, "raisons": [], "sortie": {"evenements": ev, "nombre": len(ev), "concernes": [x["cle"] for x in ev], "changement": bool(ev), "inchanges": len(set(A) & set(B)) - sum(x["genre"] == "CHANGE" for x in ev)}}


def rapprocher(e: dict, ctx: dict) -> dict:
    """Comptes et permissions d'un logiciel, confrontés aux personnes et aux mandats natifs. Constate des écarts ; n'accorde, ne retire et ne déduit aucun droit."""
    MD._champs(e, ("comptes", "personnes", "permissions"))
    org, at = ctx["org"], ctx["at"]
    aff = MD._affectations(org, at)
    connus, actifs = {a["actor_ref"] for a in org["actor_assignment_extension"]["actors"]}, {a["actor_ref"] for a in aff}
    ec, ok = [], []
    dire = lambda code, **x: ec.append({"ecart": code, **x})  # noqa: E731
    vus = set()
    for c in e["comptes"]:
        a = e["personnes"].get(c["compte"])
        vus.add(a)
        if a is None or a not in connus:
            dire("COMPTE_SANS_PERSONNE_CONNUE", compte=c["compte"], actif=c.get("actif"))
            continue
        if a not in actifs and c.get("actif"):
            dire("COMPTE_OUVERT_SANS_AFFECTATION_ACTIVE", compte=c["compte"], acteur=a)
        for p in c["permissions"]:
            m = e["permissions"].get(p)
            if m is None:
                dire("PERMISSION_SANS_CORRESPONDANCE_DECLAREE", compte=c["compte"], permission=p)
            elif not MD.mandat(org, at, m, a):
                dire("PERMISSION_SANS_MANDAT", compte=c["compte"], acteur=a, permission=p, mandat=m)
            else:
                ok.append({"compte": c["compte"], "acteur": a, "permission": p, "mandat": m})
        for p, m in e["permissions"].items():
            if p not in c["permissions"] and MD.mandat(org, at, m, a):
                dire("MANDAT_SANS_PERMISSION", compte=c["compte"], acteur=a, permission=p, mandat=m)
    for p, a in e["personnes"].items():
        if p not in {c["compte"] for c in e["comptes"]}:
            dire("PERSONNE_SANS_COMPTE", compte=p, acteur=a)
    return {"conforme": True, "raisons": [], "sortie": {"concordances": ok, "ecarts": ec, "valide": not ec, "droit_accorde": False, "droit_retire": False}}


FONCTIONS = {"connecteur.appeler": appeler, "evenements.comparer": comparer_etats, "identite.rapprocher": rapprocher}
