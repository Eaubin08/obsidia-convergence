"""P1-FUNCTIONAL-01 : fonctions natives qu'un workflow du service peut réellement exécuter (liste fermée).

Aucune n'a d'effet réel : lecture, calcul, ou exécution confinée dans WSL. `effet.demander` interroge la porte KX108, qui répond HOLD.
Chaque fonction rend {"conforme": bool, "sortie": …, "raisons": […]} ; le service mesure la durée et conserve la sortie.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U


def _champs(e: dict, requis: tuple, permis: tuple = ()) -> None:
    if manque := [k for k in requis if e.get(k) in (None, "", [])]:
        raise ValueError("ENTREE_INCOMPLETE:" + ",".join(manque))
    if inconnus := sorted(set(e) - {*requis, *permis}):
        raise ValueError("ENTREE_INCONNUE:" + ",".join(inconnus))


def examiner_organisation(e, ctx):
    import obsidia_product_structural_optimization_v1 as O
    _champs(e, ())
    d, _ = N.dossiers_missions(ctx["org"], ctx["at"])
    a = O.analyze_structure(U.modele_structurel(ctx["org"]))
    return {"conforme": d["conforme"], "raisons": d.get("raisons", []), "sortie": {"missions": d["dossiers"], "taches_bloquees": d["taches_bloquees"], "delegations": d["delegations"], "constats": [f"{x['kind']}:{x.get('entity') or x.get('entities')}" for x in a.get("findings", [])]}}


def gouverner_organisation(e, ctx):
    import obsidia_p1_organization_campaign_v1 as C
    _champs(e, ())
    vues = N._muet(C._vues, ctx["org"], ctx["at"], ctx["base"])
    r = N._muet(U.chaine_gouverner, ctx["org"], admin=vues.get, porte=ctx["porte"](), at=ctx["at"])
    return {"conforme": r["conforme"], "raisons": [x["etape"] for x in r["etapes"] if not x.get("conforme", True)], "sortie": {"chaine_sha256": r["chaine_sha256"], "etapes": [[x["etape"], x["statut"]] for x in r["etapes"]]}}


def traduire(e, ctx):
    _champs(e, ("valeur",), ("format",))
    if e.get("format", "JSON") == "PYTHON_SOURCE":
        r = U.traduire_structure(e["valeur"])
        return {"conforme": r["status"] == "STRUCTURAL_TRANSLATION_CANDIDATE", "raisons": [r["reason"]] if r["reason"] else [], "sortie": {"statut": r["status"], "unites": r["unites"]}}
    r = U.representer(e["valeur"], source_ref="p1:service")
    return {"conforme": True, "raisons": [], "sortie": {"statut": r["status"], "termes": r["termes"], "graphe_sha256": r["graphe_sha256"]}}


def planifier_capacite(e, ctx):
    import obsidia_p1_resources_v1 as R
    _champs(e, ("besoins",))
    p = R.placer(ctx["org"], e["besoins"], ctx["at"])
    c = R.conflits(ctx["org"], e["besoins"], {"plan": p["plan"]}, ctx["at"]) if p["plan"] else []
    return {"conforme": p["etat"] == "PROPOSE" and not c, "raisons": p["refus"] + [x["type"] for x in c], "sortie": p}


def _mandat(ctx: dict) -> dict:
    """Mandat de construction CANDIDATE, borné à la mission et à une heure ; il ne permet que de produire un candidat confiné. Daté à l'heure réelle, celle que lit l'organe natif ; les droits, eux, ont déjà été jugés à l'heure du service."""
    from datetime import datetime, timedelta, timezone
    return {"mandate_id": "service:" + ctx["mission_ref"], "allowed_operations": ["CONSTRUCT"], "allowed_formats": ["PYTHON_SOURCE"], "rights": ["READ", "BUILD_CANDIDATE"], "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}


def construire_outil(e, ctx):
    import obsidia_p1_chain_organs_v1 as B
    _champs(e, ("besoin",))
    r = N._muet(U.chaine_construire, e["besoin"], mandat=_mandat(ctx), base=ctx["base"], porte=ctx["porte"](), contexte=B.contexte())
    refus = [[x["etape"], x["statut"]] for x in r["etapes"] if not x.get("conforme", True)] or ([[r["etapes"][-3]["etape"], r["etapes"][-3]["statut"]]] if not r["conforme"] else [])
    sortie = {"chaine_sha256": r["chaine_sha256"], "etapes": [[x["etape"], x["statut"]] for x in r["etapes"]]}
    if r["conforme"]:
        f = next(Path(ctx["base"]).rglob("preparation_001.json"))
        sortie |= {"candidat": json.loads(f.read_text(encoding="utf-8"))["candidate_content"], "candidat_sha256": r["candidat_sha256"]}
        if N._sha(sortie["candidat"].encode()) != r["candidat_sha256"]:
            return {"conforme": False, "raisons": ["CANDIDAT_DIVERGENT"], "sortie": sortie}
    return {"conforme": r["conforme"], "raisons": refus, "sortie": sortie}


def optimiser_outil(e, ctx):
    import obsidia_p1_chain_organs_v1 as B
    import obsidia_p1_engineering_projects_v1 as EP
    _champs(e, ("avant", "apres", "fonctions", "objectif", "cas"))
    r = N._muet(U.chaine_optimiser, e["avant"], e["apres"], e["fonctions"], objectif=e["objectif"], cas=e["cas"], tester=EP.run_sandbox_tests, porte=ctx["porte"](), contexte=B.contexte(), base=ctx["base"])
    return {"conforme": r["conforme"], "raisons": [[x["etape"], x["statut"]] for x in r["etapes"] if not x.get("conforme", True)], "sortie": {"chaine_sha256": r["chaine_sha256"], "etapes": [[x["etape"], x["statut"]] for x in r["etapes"]], "candidat": e["apres"] if r["conforme"] else None}}


def executer_outil(e, ctx):
    """Exécute un outil candidat dans le bac à sable natif (sans réseau). Le retour vient de l'exécution, pas d'une déclaration."""
    import obsidia_p1_engineering_projects_v1 as EP
    _champs(e, ("source", "appels"))
    sentinelle = "\u0000valeur-demandee"                                      # appel sans attendu : on veut la valeur produite, pas un verdict
    r = N._muet(EP.run_sandbox_tests, e["source"], [{**x, "attendu": x.get("attendu", sentinelle)} for x in e["appels"]])
    attendus, valeurs, ko = {x["nom"]: "attendu" in x for x in e["appels"]}, {}, []
    for x in r.get("results", []):
        if attendus[x["name"]]:
            ko += [x["name"] + ":" + x["detail"][:120]] if x["status"] != "PASS" else []
        elif " OBTENU " in x["detail"]:
            valeurs[x["name"]] = json.loads(x["detail"].split(" OBTENU ", 1)[1])
        else:
            ko.append(x["name"] + ":" + x["detail"][:120])
    complet = r["status"] in ("ALL_PASS", "FAILED") and not r.get("load_error") and len(r.get("results", [])) == len(e["appels"])
    return {"conforme": complet and not ko, "raisons": ko if complet else [r["status"], str(r.get("load_error"))[:120]], "sortie": {"valeurs": valeurs, "verifies": sum(attendus.values()) - len(ko), "isolation": r.get("isolation")}}


def composer_besoin(e, ctx):
    """Traducteur de besoins : classes de `T.CLASSES`, refus nommé sinon."""
    import obsidia_p1_need_translation_v1 as T
    _champs(e, ("besoin",))
    r = T.traduire(e["besoin"], org=ctx["org"], mandat=_mandat(ctx))
    return {"conforme": True, "raisons": [], "sortie": r}


def optimiser_processus(e, ctx):
    import obsidia_p1_process_optimization_v1 as P
    _champs(e, ("avant", "propositions"), ("garanties", "tours"))
    r = P.comparer(e["avant"], e["propositions"], ctx, garanties=e.get("garanties"), tours=min(int(e.get("tours", 3)), 7))
    return {"conforme": bool(r["admissibles"]), "raisons": [] if r["admissibles"] else ["AUCUNE_PROPOSITION_RECEVABLE"], "sortie": r}


def demander_effet(e, ctx):
    _champs(e, ("operation",), ("cible",))
    p = U.porte_noyau()
    return {"conforme": False, "raisons": ["PORTE_KX108:" + str(p.get("status")) + ":" + str(p.get("reason"))], "sortie": p}


def reunifier(e, ctx):
    import obsidia_p1_functional_reunification_v1 as RF
    return RF.etape(e, ctx)


def piloter(e, ctx):
    """Pilote interne : raisonne sur un relevé fourni en entrée ; ne lit rien sur le poste."""
    import obsidia_p1_internal_pilot_v1 as IP
    return IP.etape(e, ctx)


def controler_resultat(e, ctx):
    """Contrôle déclaré d'un résultat métier : égalités et bornes. Le verdict est une SORTIE (il ouvre une branche), pas une panne ; `bloquant` en fait un refus."""
    _champs(e, ("valeur", "regles"), ("bloquant",))
    ko = []
    for r in e["regles"]:
        v = e["valeur"]
        try:
            for k in filter(None, str(r.get("champ", "")).split(".")):
                v = v[int(k)] if isinstance(v, list) else v[k]
            ok = {"egal": lambda: v == r["attendu"], "au_moins": lambda: v >= r["attendu"], "au_plus": lambda: v <= r["attendu"], "non_vide": lambda: bool(v)}[r["regle"]]()
        except (KeyError, TypeError, IndexError, ValueError):
            ok = False
        if not ok:
            ko.append(f"{r.get('champ', '')}:{r.get('regle')}")
    return {"conforme": not (ko and e.get("bloquant")), "raisons": ko if e.get("bloquant") else [], "sortie": {"valide": not ko, "ecarts": ko, "regles": len(e["regles"])}}


FONCTIONS = {"organisation.examiner": examiner_organisation, "organisation.gouverner": gouverner_organisation, "besoin.traduire": traduire, "besoin.composer": composer_besoin, "processus.optimiser": optimiser_processus, "capacite.planifier": planifier_capacite,
             "outil.construire": construire_outil, "outil.optimiser": optimiser_outil, "outil.executer": executer_outil, "effet.demander": demander_effet, "reunification.etape": reunifier, "metier.controler": controler_resultat, "pilote.etape": piloter}


def _metiers() -> None:
    """Fonctions métiers issues d'EXPLOITATION : même registre, même service, mêmes contrôles."""
    from obsidia_p1_business_apps_v1 import FONCTIONS as A
    from obsidia_p1_business_domains_v1 import FONCTIONS as M
    from obsidia_p1_domain_optimization_v1 import FONCTIONS as O
    from obsidia_p1_governance_depth_v1 import examiner
    from obsidia_p1_interoperability_v1 import FONCTIONS as I
    from obsidia_p1_operation_v1 import FONCTIONS as E
    FONCTIONS.update({**M, **O, **A, **I, **E, "incident.examiner": examiner})


_metiers()


def executer(nom: str, entree: dict, ctx: dict) -> dict:
    base = Path(tempfile.mkdtemp(prefix="p1svc_"))
    try:
        r = FONCTIONS[nom](entree, {**ctx, "base": base})
    except Exception as exc:  # noqa: BLE001 — une panne d'organe est un refus de l'étape, jamais une réussite
        r = {"conforme": False, "raisons": [f"{type(exc).__name__}:{str(exc)[:200]}".replace(str(Path.home()), "~")], "sortie": None}
    finally:
        N._muet(shutil.rmtree, base, True)
    return json.loads(json.dumps(r, ensure_ascii=False, default=str))
