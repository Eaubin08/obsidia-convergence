"""P1-FUNCTIONAL-02 : porteurs de ressources déclarés dynamiquement (machines, personnes, agents, services, outils) et planification de plusieurs missions.

Prolonge `obsidia_p1_resources_v1`, qui reste le SEUL planificateur. Aucun nom de machine n'est écrit ici. Rien n'est alloué : une réservation est interne à
l'ordonnanceur (deux étapes de laboratoire ne se marchent pas dessus) ; disponible ne veut pas dire autorisé.
Une machine distante n'est jamais « observée » depuis ce poste : sa capacité reste une déclaration, et le plan le dit.
"""
from __future__ import annotations

import copy
import hashlib
import os
import platform
import shutil
from datetime import timedelta
from pathlib import Path

import obsidia_p1_resources_v1 as R
from obsidia_p1_service_store_v1 import Refus, iso, sha

GENRES = ("MACHINE_LOCALE", "MACHINE_DISTANTE", "PERSONNE", "AGENT", "SERVICE", "PROCESSUS", "OUTIL")
FRAICHEUR_S = 900
AUTORITE = {"resources_allocation_authority": "NONE", "allouee": False, "autorisee": False}


def poste() -> str:
    """Empreinte de ce poste : sert à refuser d'« observer » d'ici une machine qui est ailleurs. Ce n'est pas une identité prouvée."""
    return hashlib.sha256(f"p1-poste|{platform.node()}|{platform.machine()}|{platform.system()}".encode()).hexdigest()


def mesurer() -> dict:
    """Ce poste, maintenant, en lecture seule."""
    out = {"processeurs": {"valeur": os.cpu_count() or 0, "unite": "processeur"}, "disque-libre": {"valeur": round(shutil.disk_usage(Path.home().anchor).free / 1e9, 2), "unite": "Go"}}
    if os.name == "nt":
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("charge", ctypes.c_ulong), *((n, ctypes.c_ulonglong) for n in ("total", "libre", "a", "b", "c", "d", "e"))]
        m = M()
        m.l = ctypes.sizeof(M)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            out["memoire-libre"] = {"valeur": round(m.libre / 1e9, 2), "unite": "Go"}
    for o in ("git", "wsl", "lean"):
        out["outil-" + o] = {"valeur": int(shutil.which(o) is not None), "unite": "present"}
    return out


# ───────────── vue unique des capacités : organisation + porteurs reconnus ─────────────
def vue(e, org: dict, at: str) -> dict:
    """Ajoute aux observations de l'organisation celles des porteurs RECONNUS. Un porteur retiré, remplacé ou révoqué disparaît aussitôt."""
    from obsidia_p1_client_service_v1 import I
    ps = [o for o in e.lister("porteur") if o["corps"]["etat"] == "RECONNU"]
    if not ps:
        return org
    out = {**org, "mission_extension": {**org["mission_extension"], "resource_observations": list(org["mission_extension"]["resource_observations"])}}
    for o in ps:
        c, obs = o["corps"], o["corps"]["observation"]
        frais = obs and (I._time(at) - I._time(obs["a"])).total_seconds() <= FRAICHEUR_S
        for n, d in c["ressources"].items():
            v, src = d["valeur"], "DECLARED"
            if c["genre"] == "MACHINE_LOCALE" and n in (obs or {}).get("mesures", {}):
                if not frais:                                                  # une mesure périmée ne vaut plus : la ressource redevient inconnue
                    continue
                v, src = min(v, obs["mesures"][n]["valeur"]), "OBSERVED"        # on ne promet jamais plus que ce qui a été vu
            x = {"observation_ref": f"observation:{o['ref']}:{n}", "resource_ref": f"{o['ref']}:{n}", "capacity_value": v, "capacity_unit": d["unite"], "status": src if v > 0 else "UNAVAILABLE_DECLARED", "evidence_refs": ["objet:" + o["sha"]], "valid_from_utc": c.get("de") or c["a"], "valid_to_utc": c.get("jusqu_a")}
            out["mission_extension"]["resource_observations"].append(x)
    return out


def capacites(e, org: dict, at: str) -> dict[str, float]:
    f, refus = R.fenetres(vue(e, org, at), at)
    return {r: R._capacite(x, 0) for r, x in f.items() if not any(y.endswith(":" + r) for y in refus)}


# ───────────── opérations ─────────────
def declarer(s, q, e, porteur_ref, genre, ressources, de=None, jusqu_a=None, roles=None):
    if genre not in GENRES or not s_ref(porteur_ref):
        raise Refus("PORTEUR_INVALIDE", 400, list(GENRES))
    if not isinstance(ressources, dict) or not ressources or any(not isinstance(v, dict) or set(v) != {"valeur", "unite"} or isinstance(v["valeur"], bool) or not isinstance(v["valeur"], (int, float)) or v["valeur"] < 0 or not v["unite"] for v in ressources.values()):
        raise Refus("RESSOURCES_INVALIDES", 400, "{nom: {valeur, unite}}")
    if any(x is not None and _t(x) is None for x in (de, jusqu_a)):
        raise Refus("PERIODE_INVALIDE", 400)
    if e.trouver("porteur", porteur_ref):
        raise Refus("PORTEUR_DEJA_DECLARE", 409)
    r = e.ecrire("porteur", porteur_ref, {"genre": genre, "etat": "DECLARE", "ressources": ressources, "roles": sorted(roles or []), "de": de, "jusqu_a": jusqu_a, "a": s._at(), "declare_par": q.acteur, "reconnu_par": None, "poste": poste() if genre == "MACHINE_LOCALE" else None, "observation": None, "remplace": None, "remplace_par": None}, attendu=0)
    return {"porteur_ref": porteur_ref, "etat": "DECLARE", "version": r["version"], "suite": "une autre personne doit le reconnaître avant tout usage", **AUTORITE}


def _t(x):
    from obsidia_p1_client_service_v1 import I
    return I._time(x)


def s_ref(x) -> bool:
    from obsidia_p1_client_service_v1 import _REF
    return isinstance(x, str) and bool(_REF.match(x))


def _changer(e, o, **v):
    return e.ecrire("porteur", o["ref"], {**o["corps"], **v}, attendu=o["version"])


def reconnaitre(s, q, e, porteur_ref):
    """Une personne, distincte de celle qui a déclaré. Reconnaître une machine ne prouve pas son indépendance et ne lui donne aucun pouvoir."""
    s._humain(q)
    o = e.lire("porteur", porteur_ref)
    if o["corps"]["etat"] != "DECLARE":
        raise Refus("PORTEUR_NON_RECONNAISSABLE", 409, o["corps"]["etat"])
    if q.acteur == o["corps"]["declare_par"]:
        raise Refus("SEPARATION_DES_ROLES", 403)
    r = _changer(e, o, etat="RECONNU", reconnu_par=q.acteur)
    return {"porteur_ref": porteur_ref, "etat": "RECONNU", "version": r["version"], **AUTORITE}


def observer(s, q, e, porteur_ref):
    o = e.lire("porteur", porteur_ref)
    c = o["corps"]
    if c["genre"] != "MACHINE_LOCALE" or c["poste"] != poste():
        raise Refus("OBSERVATION_IMPOSSIBLE_D_ICI", 409, "seule une machine déclarée locale, sur ce poste, est mesurée ; ailleurs, la capacité reste déclarée")
    if c["etat"] in ("RETIRE", "REMPLACE", "REVOQUE"):
        raise Refus("PORTEUR_" + c["etat"], 409)
    m = mesurer()
    _changer(e, o, observation={"a": s._at(), "mesures": m})
    ecarts = {n: {"declare": d["valeur"], "observe": m[n]["valeur"]} for n, d in c["ressources"].items() if n in m and d["valeur"] > m[n]["valeur"]}
    return {"porteur_ref": porteur_ref, "mesures": m, "declare_au_dela_de_l_observe": ecarts, "valable_s": FRAICHEUR_S}


def retirer(s, q, e, porteur_ref, motif, revoquer=False):
    o = e.lire("porteur", porteur_ref)
    if o["corps"]["etat"] in ("RETIRE", "REMPLACE", "REVOQUE"):
        raise Refus("PORTEUR_" + o["corps"]["etat"], 409)
    etat = "REVOQUE" if revoquer in (True, "true", "oui") else "RETIRE"
    r = _changer(e, o, etat=etat, motif=str(motif)[:300])
    return {"porteur_ref": porteur_ref, "etat": etat, "version": r["version"]}


def remplacer(s, q, e, porteur_ref, nouveau_ref):
    """L'ancien et le nouveau doivent être reconnus. Les étapes qui nomment l'ancien ne sont pas réécrites : elles sont signalées."""
    a, n = e.lire("porteur", porteur_ref), e.lire("porteur", nouveau_ref)
    if a["corps"]["etat"] != "RECONNU" or n["corps"]["etat"] != "RECONNU" or a["ref"] == n["ref"]:
        raise Refus("REMPLACEMENT_REFUSE", 409, {"ancien": a["corps"]["etat"], "nouveau": n["corps"]["etat"]})
    manque = {k: v for k, v in a["corps"]["ressources"].items() if k not in n["corps"]["ressources"] or n["corps"]["ressources"][k]["unite"] != v["unite"]}
    _changer(e, n, remplace=porteur_ref)
    _changer(e, a, etat="REMPLACE", remplace_par=nouveau_ref)
    touchees = [{"mission_ref": m["ref"], "etape": t["id"]} for m in e.lister("mission") if m["corps"]["etat"] not in ("CLOTUREE", "ANNULEE", "TERMINEE") for t in m["corps"]["workflow"]["etapes"] if t["id"] not in m["corps"]["resultats"] and any(r.startswith(porteur_ref + ":") for r in t.get("ressources") or {})]
    return {"ancien": porteur_ref, "nouveau": nouveau_ref, "ressources_non_reprises": sorted(manque), "etapes_a_modifier": touchees}


def etat(s, q, e):
    """Sept lectures séparées, jamais confondues : déclarée, observée, vérifiée, disponible, réservée, allouée, autorisée."""
    at = s._at()
    org = s._org(e)["corps"]["organisation"]
    cap, pris = capacites(e, org, at), {}
    for b in e.baux():
        if b["genre"] == "ressource":
            pris[b["ref"]] = pris.get(b["ref"], 0) + b["quantite"]
    lignes, porteurs = {}, {o["ref"]: o["corps"] for o in e.lister("porteur")}
    for r, c in porteurs.items():
        for n, d in c["ressources"].items():
            o = (c["observation"] or {}).get("mesures", {}).get(n)
            k = f"{r}:{n}"
            lignes[k] = {"porteur": r, "genre": c["genre"], "etat_du_porteur": c["etat"], "declaree": d["valeur"], "observee": o["valeur"] if o else None, "observee_le": c["observation"]["a"] if o else None, "verifiee": bool(o) and d["valeur"] <= o["valeur"]}
    for x in org["mission_extension"]["resource_observations"]:
        lignes.setdefault(x["resource_ref"], {"porteur": None, "genre": "ORGANISATION", "etat_du_porteur": None, "declaree": x.get("capacity_value"), "observee": None, "observee_le": None, "verifiee": False})
    for k, l in lignes.items():
        l.update(reservee=pris.get(k, 0), disponible=max(0, cap.get(k, 0) - pris.get(k, 0)), **{x: AUTORITE[x] for x in ("allouee", "autorisee")})
    return {"a": at, "ressources": lignes, "limite": "disponible ne veut pas dire autorisé ; une réservation est interne à l'ordonnanceur", **AUTORITE}


# ───────────── plan de plusieurs missions ─────────────
def _ensemble(s, e, sans: tuple = ()) -> tuple[dict, dict, dict]:
    """Missions ouvertes et confiées → vue, besoins et priorités pour le planificateur natif. Une étape faite n'est plus à placer."""
    org, at = s._org(e)["corps"]["organisation"], s._at()
    lims = {x["mission_ref"]: x.get("deadline_utc") for x in org["mission_extension"]["missions"]}
    ms, ins = {o["ref"]: o["corps"] for o in e.lister("mission")}, {o["ref"]: o["corps"] for o in e.lister("ordonnancement")}
    act = [r for r, m in ms.items() if m["etat"] not in ("TERMINEE", "CLOTUREE", "ANNULEE", "REFUSEE") and r in ins and ins[r]["etat"] == "ACTIF" and not ins[r]["quarantaine"]]
    v, besoins = {"missions": [{"mission_ref": r, "deadline_utc": lims.get(r)} for r in act], "tasks": [], "dependencies": [], "resource_observations": [x for x in vue(e, org, at)["mission_extension"]["resource_observations"] if x["resource_ref"] not in sans]}, {}
    for r in act:
        m, b = ms[r], s._besoins(e, ms[r])
        reste = [t for t in m["workflow"]["etapes"] if t["id"] not in m["resultats"]]
        for t in reste:
            k = f"{r}/{t['id']}"
            v["tasks"].append({"task_ref": k, "mission_ref": r, "resource_refs": sorted(t.get("ressources") or {})})
            besoins[k] = b[t["id"]]
            v["dependencies"] += [{"from_task_ref": k, "to_task_ref": f"{r}/{x}"} for x in t["depend_de"] if x not in m["resultats"]]
            for a in ins[r]["apres"]:                                          # dépendance entre missions : toutes les étapes amont restantes, ou la seule étape nommée
                if a["mission_ref"] in act:
                    am = ms[a["mission_ref"]]
                    v["dependencies"] += [{"from_task_ref": k, "to_task_ref": f"{a['mission_ref']}/{y['id']}"} for y in am["workflow"]["etapes"] if y["id"] not in am["resultats"] and a.get("etape") in (None, y["id"])]
    return {"mission_extension": v}, besoins, {r: ins[r]["priorite"] for r in act}


def _placer(vu: dict, besoins: dict, prio: dict, at: str) -> dict:
    """Le planificateur natif, appelé par niveau de priorité : ce qui est plus prioritaire est placé d'abord et ne bouge plus. L'amont d'une mission prioritaire est relevé avec elle."""
    m = vu["mission_extension"]
    p = dict(prio)
    dep = {(d["from_task_ref"].split("/")[0], d["to_task_ref"].split("/")[0]) for d in m["dependencies"]}
    for _ in p:
        for a, b in dep:
            p[b] = max(p[b], p[a])
    fixes, plan = {}, None
    for n in sorted(set(p.values()), reverse=True):
        hors = tuple(t["task_ref"] for t in m["tasks"] if p[t["mission_ref"]] < n)
        plan = R.placer(vu, besoins, at, fixes=fixes, exclure=hors)
        if plan["etat"] != "PROPOSE":
            return plan
        fixes = {t: tuple(x) for t, x in plan["plan"].items()}
    return plan


def planifier(s, q, e):
    """Plan proposé pour toutes les missions confiées ; relu par le contrôleur de conflits indépendant. Impossible en entier : on dit quelles missions tiennent encore."""
    vu, b, prio = _ensemble(s, e)
    at = s._at()
    if not vu["mission_extension"]["tasks"]:
        raise Refus("RIEN_A_PLANIFIER", 409)
    p, ecartees, tests = _placer(vu, b, prio, at), [], []
    refus = p["refus"]
    while p["etat"] != "PROPOSE" and len(ecartees) < len(prio):                 # mode dégradé : retirer d'abord les moins prioritaires, sans jamais laisser une mission sans son amont
        reste = [r for r in prio if r not in ecartees]
        amont = {d["to_task_ref"].split("/")[0] for d in vu["mission_extension"]["dependencies"] if d["from_task_ref"].split("/")[0] in reste and d["from_task_ref"].split("/")[0] != d["to_task_ref"].split("/")[0]}
        for r in sorted((x for x in reste if x not in amont), key=lambda x: (not any(f":{x}/" in z for z in p["refus"]), prio[x], x)):
            ecartees.append(r)
            break
        garde = {r for r in prio if r not in ecartees}
        if not garde:
            break
        m = vu["mission_extension"]
        sous = {"mission_extension": {**m, "missions": [x for x in m["missions"] if x["mission_ref"] in garde], "tasks": [t for t in m["tasks"] if t["mission_ref"] in garde], "dependencies": [d for d in m["dependencies"] if d["from_task_ref"].split("/")[0] in garde and d["to_task_ref"].split("/")[0] in garde]}}
        p = _placer(sous, b, {r: prio[r] for r in garde}, at)
        tests.append({"sans": list(ecartees), "etat": p["etat"]})
    if p["etat"] != "PROPOSE":
        raise Refus("PLAN_REFUSE", 409, refus)
    c = R.conflits(vu, b, {"global": p["plan"]}, at)
    if c:
        raise Refus("PLAN_EN_CONFLIT", 409, c)
    a = e.trouver("plan_global", "plan")
    corps = {"plan": p, "besoins": b, "vue": vu, "a": at}
    r = e.ecrire("plan_global", "plan", corps, attendu=a["version"] if a else 0)
    return {"version": r["version"], "etat": "PROPOSE" if not ecartees else "PROPOSE_DEGRADE", "plan": p["plan"], "duree_totale_h": p["duree_totale_h"], "borne_inferieure_h": p["borne_inferieure_h"], "missions_ecartees": ecartees, "motifs": refus, "essais": tests, "suppositions": p["suppositions"],
            "capacites_declarees_non_observees": sorted({x["resource_ref"] for x in vu["mission_extension"]["resource_observations"] if x["status"] != "OBSERVED"}), **AUTORITE}


def reviser(s, q, e):
    """Compare le dernier plan proposé à la situation actuelle, par la révision native. L'ancien plan reste lisible."""
    a = e.lire("plan_global", "plan")
    vu, b, _ = _ensemble(s, e)
    avant = a["corps"]
    h = max(0.0, (s.horloge() - _t(avant["a"])).total_seconds() / 3600)
    apres = copy.deepcopy(avant["vue"])
    apres["mission_extension"]["resource_observations"] = vu["mission_extension"]["resource_observations"]
    r = R.reviser(avant["vue"], avant["plan"], apres, avant["besoins"], avant["a"], h)
    if r["etat"] == "REVISION_PROPOSEE":
        c = {**{k: v for k, v in avant["plan"].items() if k != "plan_sha256"}, "plan": r["plan"], "duree_totale_h": r["duree_h"][1]}
        e.ecrire("plan_global", "plan", {**avant, "plan": {**c, "plan_sha256": sha_native(c)}, "vue": apres, "origine": "REVISION"}, attendu=a["version"])
    return {**r, **AUTORITE}


def sha_native(c) -> str:
    import obsidia_p1_native_organs_v1 as N
    return N._sha(c)


def continuite(s, q, e):
    """Pour chaque ressource employée : que resterait-il si elle disparaissait maintenant ? Simulation, rien n'est retiré."""
    vu, b, prio = _ensemble(s, e)
    at, out = s._at(), {}
    for r in sorted({x for t in vu["mission_extension"]["tasks"] for x in t["resource_refs"]}):
        directes = {t["mission_ref"] for t in vu["mission_extension"]["tasks"] if r in t["resource_refs"]}
        arretees, dep = set(directes), {(d["to_task_ref"].split("/")[0], d["from_task_ref"].split("/")[0]) for d in vu["mission_extension"]["dependencies"]}
        while x := {y for am, y in dep if am in arretees} - arretees:
            arretees |= x
        out[r] = {"missions_touchees": sorted(directes), "arretees_en_aval": sorted(arretees - directes), "continuent": sorted(set(prio) - arretees)}
    return {"a": at, "pertes": out, "simulation": True, **AUTORITE}


OPERATIONS = {
    "ressource.declarer": (declarer, "ORGANISER", ("porteur_ref", "genre", "ressources"), ("de", "jusqu_a", "roles")),
    "ressource.reconnaitre": (reconnaitre, "APPROUVER", ("porteur_ref",), ()),
    "ressource.observer": (observer, "ORGANISER", ("porteur_ref",), ()),
    "ressource.retirer": (retirer, "ORGANISER", ("porteur_ref", "motif"), ("revoquer",)),
    "ressource.remplacer": (remplacer, "ORGANISER", ("porteur_ref", "nouveau_ref"), ()),
    "ressource.etat": (etat, "LIRE", (), ()),
    "ressource.planifier": (planifier, "PILOTER", (), ()),
    "ressource.reviser": (reviser, "PILOTER", (), ()),
    "ressource.continuite": (continuite, "LIRE", (), ())}
