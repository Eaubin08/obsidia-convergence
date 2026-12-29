"""P1-FUNCTIONAL-02 : ordonnanceur natif des missions du service.

NON SOUVERAIN. Il n'exécute rien lui-même : il choisit une mission admissible, la prend par un bail, puis appelle `Service.appeler("mission.avancer")`,
avec les mêmes contrôles que la CLI et l'API. Il agit sous un mandat daté donné par la personne responsable de la mission, relu avant CHAQUE opération.
Il ne peut ni approuver, ni lever un HOLD, ni lever une quarantaine : ces gestes exigent une personne.
Les états canoniques restent ceux du service et de la mission bornée native ; `situation` les LIT et les nomme, elle n'est pas une seconde machine à états.
Exécution « au moins une fois », avec un seul résultat retenu ; jamais « exactement une fois ».
"""
from __future__ import annotations

import argparse
import dataclasses
import os
import secrets
import subprocess
import sys
import threading
import time
from datetime import timedelta
from pathlib import Path

from obsidia_p1_service_store_v1 import Refus, canon, iso, sha

BAIL_S, BATTEMENT_S, INTERRUPTIONS_MAX = 60.0, 5.0, 3
STRATEGIES = ("EQUITABLE", "PRIORITE", "ANCIENNETE", "ECHEANCE", "COURTE")
AUTORITE_ORDONNANCEUR = {"scheduler_sovereign_authority": "NONE", "decision_authority": "KX108_ONLY", "execution_authorized": False}
PRENABLES = ("PRETE", "EN_REPRISE", "INTERROMPUE")
# situation lue → (états canoniques possibles, qui peut en sortir)
SITUATIONS = {
    "RECUE": ("OUVERTE, EN_COURS sans mandat", "la personne responsable confie la mission"), "PRETE": ("OUVERTE, EN_COURS", "l'ordonnanceur"), "ATTENTE_DEPENDANCE": ("OUVERTE, EN_COURS", "la mission amont"),
    "ATTENTE_RESSOURCE": ("OUVERTE, EN_COURS, BLOQUEE", "le retour de la ressource"), "ATTENTE_QUOTA": ("OUVERTE, EN_COURS", "la fenêtre de quota suivante"), "ATTENTE_MANDAT": ("OUVERTE, EN_COURS", "la personne responsable renouvelle le mandat"),
    "ATTENTE_DROIT": ("BLOQUEE", "droit rétabli puis reprise par une personne"), "ATTENTE_APPROBATION": ("EN_ATTENTE", "une personne habilitée, distincte"), "EN_COURS": ("EN_COURS avec étape prise", "le travailleur, ou l'expiration de son bail"),
    "SUSPENDUE": ("SUSPENDUE", "une personne responsable"), "REFUSEE": ("REFUSEE", "une modification de l'étape refusée"), "INTERROMPUE": ("EN_COURS, bail expiré", "l'ordonnanceur : récupération native"), "EN_REPRISE": ("EN_COURS après récupération", "l'ordonnanceur"),
    "TERMINEE": ("TERMINEE, CLOTUREE", "-"), "ANNULEE": ("ANNULEE", "-"), "EN_ERREUR": ("BLOQUEE par une étape en échec", "une personne : correction ou reprise"), "QUARANTAINE": ("tout état douteux ou interrompu trop souvent", "une personne : réconciliation")}


def _sv():
    import obsidia_p1_client_service_v1 as S
    return S


# ───────────── mandat donné à l'ordonnanceur ─────────────
def _cadre(org: dict, ref: str) -> str:
    """Ce sur quoi la personne s'est engagée : responsable, unité de rattachement, vérificateur, périmètre, échéance de la mission déclarée. Un changement annule l'effet du mandat."""
    d = next((x for x in org["mission_extension"]["missions"] if x["mission_ref"] == ref), None)
    u = next((x for x in org["organization_lifecycle_extension"]["units"] if d and x.get("unit_ref") == d.get("unit_ref")), None)
    return sha([{k: d.get(k) for k in sorted(d) if k not in ("document_state",)}, u]) if d else ""


def _cliche(s, e) -> dict:
    """Une lecture de l'organisation pour tout un tour de CHOIX. Au moment d'agir, le droit est relu (`mission.avancer`)."""
    oo = s._org(e)
    org = oo["corps"]["organisation"]
    return {"oo": oo, "org": org, "actifs": s._actifs(org), "clients": e.lister("client"), "revoques": s.magasin.revoques()}


def mandat(s, e, ref: str, o: dict | None = None, vue: dict | None = None) -> list[str]:
    """Raisons pour lesquelles l'ordonnanceur ne peut PAS agir maintenant ; liste vide : il peut."""
    from obsidia_p1_client_service_v1 import I
    o = o or e.trouver("ordonnancement", ref)
    if o is None:
        return ["MANDAT_ABSENT"]
    vue = vue or _cliche(s, e)
    c, org = o["corps"], vue["org"]
    if c["quarantaine"]:
        return ["QUARANTAINE"]
    if c["etat"] != "ACTIF":
        return ["MANDAT_REVOQUE"]
    if I._time(c["expire"]) <= s.horloge():
        return ["MANDAT_EXPIRE"]
    out = []
    if _cadre(org, ref) != c["cadre_sha256"]:
        out.append("CADRE_MODIFIE")
    d = next((x for x in org["mission_extension"]["missions"] if x["mission_ref"] == ref), None)
    if d is None or d.get("lead_actor_ref") != c["pilote"] or c["pilote"] not in vue["actifs"]:
        out.append("RESPONSABLE_MODIFIE")
    tenants = [x["ref"] for x in vue["clients"] if x["corps"]["acteur"] == c["pilote"] and x["corps"]["etat"] == "ACTIF" and "PILOTER" in x["corps"]["droits"]]
    if not tenants:
        out.append("DROIT_DU_RESPONSABLE_RETIRE")
    elif set(tenants) <= vue["revoques"]:
        out.append("IDENTITE_DU_RESPONSABLE_REVOQUEE")
    return out


# ───────────── dépendances entre missions ─────────────
def graphe(e) -> dict:
    """Graphe amont → aval, au format des relations de contrôle qualifiées (succession, atteignabilité, chemin, domination)."""
    refs = [o["ref"] for o in e.lister("mission")]
    ar = [(a["mission_ref"], o["ref"]) for o in e.lister("ordonnancement") for a in o["corps"]["apres"]]
    return {"entree": "*", "blocs": ["*", *refs], "appels": {}, "complet": True, "successions": [{"de": "*", "vers": r, "preuve": "ouverture"} for r in refs if r not in {b for _, b in ar}] + [{"de": a, "vers": b, "preuve": f"apres:{a}→{b}"} for a, b in ar]}


def dependances(e, c: dict, missions: dict | None = None) -> list[dict]:
    """État de chaque dépendance, relu à chaque tour. Une mission amont rouverte ou modifiée invalide de nouveau l'aval."""
    from obsidia_p1_client_service_v1 import _resoudre
    out = []
    for a in c["apres"]:
        m = ((missions or {}).get(a["mission_ref"]) or e.trouver("mission", a["mission_ref"]) or {"corps": None})["corps"]
        if m is None:
            out.append({**a, "etat": "DEPENDANCE_ABSENTE"})
        elif a.get("etape"):                                                    # condition de sortie : la valeur produite, pas la seule fin
            r = m["resultats"].get(a["etape"])
            if r is None:
                x = "DEPENDANCE_" + m["etat"] if m["etat"] in ("ANNULEE", "REFUSEE", "SUSPENDUE", "BLOQUEE") else "DEPENDANCE_INACHEVEE"
            else:
                try:
                    x = "SATISFAITE" if r["etat"] == "FAITE" and ("egal" not in a or _resoudre({"$de": a["etape"], "champ": a.get("champ", "")}, m["resultats"]) == a["egal"]) else "CONDITION_NON_REMPLIE"
                except (KeyError, TypeError, IndexError):
                    x = "CONDITION_ILLISIBLE"
            out.append({**a, "etat": x})
        else:
            out.append({**a, "etat": "SATISFAITE" if m["etat"] in ("TERMINEE", "CLOTUREE") else "DEPENDANCE_" + m["etat"] if m["etat"] in ("ANNULEE", "REFUSEE", "SUSPENDUE", "BLOQUEE") else "DEPENDANCE_INACHEVEE"})
    return out


# ───────────── situation d'une mission ─────────────
def _pretes(m: dict) -> list[dict]:
    return [t for t in m["workflow"]["etapes"] if t["id"] not in m["resultats"] and all(x in m["resultats"] for x in t["depend_de"])]


def situation(s, e, o: dict, i: dict | None, baux: list[dict], missions: dict | None = None, vue: dict | None = None) -> tuple[str, object]:
    """(situation, motif). Lecture pure."""
    m, c = o["corps"], i["corps"] if i else None
    if c and c["quarantaine"]:
        return "QUARANTAINE", c["quarantaine"]
    if m["etat"] in ("TERMINEE", "CLOTUREE", "ANNULEE", "REFUSEE", "SUSPENDUE"):
        return {"CLOTUREE": "TERMINEE"}.get(m["etat"], m["etat"]), m["arret"]
    if m["etat"] == "EN_ATTENTE":
        d, t = e.lire("demande", m["demande"])["corps"], next((x for x in m["workflow"]["etapes"] if x["id"] == m["arret"]["etape"]), None)
        vaut = t is not None and _sv().I._time(d["expire"]) > s.horloge() and s._liaison(m, t, (vue or _cliche(s, e))["oo"])["liaison_sha256"] == d["liaison_sha256"]
        return "ATTENTE_APPROBATION", {**m["arret"], "demande_ref": m["demande"], **({} if vaut else {"demande_perimee": True, "suite": "mission.reprendre par la personne responsable, puis nouvelle demande"})}
    if m["en_cours"]:
        j = m["en_cours"].get("bail")
        if j:
            return ("EN_COURS" if any(b["jeton"] == j for b in baux) else "INTERROMPUE"), {k: m["en_cours"].get(k) for k in ("etapes", "travailleur", "depuis")}
        vieux = (s.horloge() - _sv().I._time(m["en_cours"]["depuis"])).total_seconds() >= _sv().BAIL_S
        return ("INTERROMPUE" if vieux else "EN_COURS"), {"etapes": m["en_cours"]["etapes"], "travailleur": None}
    if m["etat"] == "BLOQUEE":
        x = m["arret"]
        if x["motif"] == "ETAPE_REFUSEE":
            return "EN_ERREUR", x
        return ("ATTENTE_RESSOURCE" if all(r.startswith("RESSOURCE_") for l in x["etapes"].values() for r in l) else "ATTENTE_DROIT"), x
    if c is None or c["etat"] != "ACTIF":
        return "RECUE", "MANDAT_REVOQUE" if c else "MISSION_NON_CONFIEE"
    if x := mandat(s, e, o["ref"], i, vue):
        return "ATTENTE_MANDAT", x
    if x := [d for d in dependances(e, c, missions) if d["etat"] != "SATISFAITE"]:
        return "ATTENTE_DEPENDANCE", x
    return ("EN_REPRISE" if c["interruptions"] and c["repris_version"] and o["version"] <= c["repris_version"] else "PRETE"), None


def _table(s, e, vue: dict | None = None) -> list[dict]:
    vue = vue or _cliche(s, e)
    ms, ins, bx = {o["ref"]: o for o in e.lister("mission")}, {o["ref"]: o for o in e.lister("ordonnancement")}, e.baux()
    return [{"o": o, "i": ins.get(r), "situation": (x := situation(s, e, o, ins.get(r), bx, ms, vue))[0], "motif": x[1]} for r, o in ms.items()]


# ───────────── opérations du service (mêmes droits par la CLI et par l'API) ─────────────
def confier(s, q, e, mission_ref, priorite=5, apres=None, duree_h=24):
    """La personne responsable confie la mission à l'ordonnanceur, pour une durée bornée. Confier de nouveau remplace priorité, dépendances et durée."""
    from obsidia_product_mission_delegation_review_v1 import _toposort
    s._humain(q)
    org = s._org(e)["corps"]["organisation"]
    s._pilote(q, org, mission_ref)
    e.lire("mission", mission_ref)
    apres, priorite, duree_h = apres or [], int(priorite), float(duree_h)
    if not 0 <= priorite <= 9 or not 0 < duree_h <= 168 or len(apres) > 20:
        raise Refus("MANDAT_INVALIDE", 400, "priorité 0 à 9, durée jusqu'à 168 h, 20 dépendances au plus")
    refs = {o["ref"] for o in e.lister("mission")}
    for a in apres:
        if not isinstance(a, dict) or set(a) - {"mission_ref", "etape", "champ", "egal"} or a.get("mission_ref") not in refs or ({"champ", "egal"} & set(a) and not a.get("etape")):
            raise Refus("DEPENDANCE_INVALIDE", 400, a)
        if a.get("etape") and a["etape"] not in {t["id"] for t in e.lire("mission", a["mission_ref"])["corps"]["workflow"]["etapes"]}:
            raise Refus("DEPENDANCE_INVALIDE", 400, a)
    aretes = [(o["ref"], a["mission_ref"]) for o in e.lister("ordonnancement") if o["ref"] != mission_ref for a in o["corps"]["apres"]] + [(mission_ref, a["mission_ref"]) for a in apres]
    if not _toposort(sorted(refs), aretes):
        raise Refus("DEPENDANCES_CYCLIQUES", 409, [f"{a}→{b}" for a, b in aretes])
    a = e.trouver("ordonnancement", mission_ref)
    if a and a["corps"]["quarantaine"]:
        raise Refus("QUARANTAINE_A_RECONCILIER", 409, a["corps"]["quarantaine"])
    r = e.ecrire("ordonnancement", mission_ref, {"etat": "ACTIF", "pilote": q.acteur, "priorite": priorite, "apres": apres, "depuis": s._at(), "expire": iso(s.horloge() + timedelta(hours=duree_h)), "cadre_sha256": _cadre(org, mission_ref),
                                                 "interruptions": 0, "repris_version": None, "quarantaine": None}, attendu=a["version"] if a else 0)
    return {"mission_ref": mission_ref, "mandat_version": r["version"], "expire": r["corps"]["expire"], "portee": "avancer les étapes admissibles ; n'approuve rien et ne lève aucun arrêt", **AUTORITE_ORDONNANCEUR}


def retirer(s, q, e, mission_ref):
    o = e.lire("ordonnancement", mission_ref)
    s._pilote(q, s._org(e)["corps"]["organisation"], mission_ref)
    r = e.ecrire("ordonnancement", mission_ref, {**o["corps"], "etat": "REVOQUE"}, attendu=o["version"])
    return {"mission_ref": mission_ref, "mandat": "REVOQUE", "mandat_version": r["version"], "effet": "aucune nouvelle étape ; une étape déjà lancée finit, sans effet réel"}


def reconcilier(s, q, e, mission_ref, motif):
    """Sortie de quarantaine : une personne responsable, après contrôle de l'accord entre l'état du service et l'état natif."""
    s._humain(q)
    o, m = e.lire("ordonnancement", mission_ref), e.lire("mission", mission_ref)["corps"]
    s._pilote(q, s._org(e)["corps"]["organisation"], mission_ref)
    if not o["corps"]["quarantaine"]:
        raise Refus("RIEN_A_RECONCILIER", 409)
    if m["en_cours"]:
        raise Refus("RECUPERATION_D_ABORD", 409, "mission.recuperer")
    s._coherente(m)
    e.versions("mission", mission_ref)
    r = e.ecrire("ordonnancement", mission_ref, {**o["corps"], "quarantaine": None, "interruptions": 0, "reconciliation": {"par": q.acteur, "motif": str(motif)[:300], "a": s._at(), "quarantaine": o["corps"]["quarantaine"]}}, attendu=o["version"])
    return {"mission_ref": mission_ref, "mandat_version": r["version"], "quarantaine": None}


def etat(s, q, e):
    """Missions admissibles et bloquées, motifs, progression, baux, travailleurs. Les travailleurs servent toutes les organisations : on n'en montre que l'état."""
    t, now = _table(s, e), s.horloge().timestamp()
    lignes = [{"mission_ref": x["o"]["ref"], "situation": x["situation"], "motif": x["motif"], "etat_canonique": x["o"]["corps"]["etat"], "faites": len(x["o"]["corps"]["resultats"]), "etapes": len(x["o"]["corps"]["workflow"]["etapes"]), "pretes": [y["id"] for y in _pretes(x["o"]["corps"])] if x["situation"] in PRENABLES else [],
               "priorite": x["i"]["corps"]["priorite"] if x["i"] else None, "mandat_expire": x["i"]["corps"]["expire"] if x["i"] else None, "interruptions": x["i"]["corps"]["interruptions"] if x["i"] else 0} for x in t]
    return {"missions": lignes, "admissibles": [x["mission_ref"] for x in lignes if x["situation"] in PRENABLES], "baux": e.baux(), "travailleurs": [{"id": w["id"], "etat": _vie(w, now), "depuis": w.get("depuis"), "strategie": w.get("strategie")} for w in s.magasin.travailleurs()], **AUTORITE_ORDONNANCEUR}


def _vie(w: dict, now: float) -> str:
    return "ARRETE" if w.get("fin") else "SANS_SIGNE_DE_VIE" if now - w["battement"] > 4 * BATTEMENT_S else "ARRET_DEMANDE" if w["arret_demande"] else "ACTIF"


def impact(s, q, e, mission_ref):
    """Ce qu'un arrêt de cette mission retient en aval ; relations de contrôle qualifiées (atteignabilité, domination)."""
    import obsidia_p1_control_relations_v1 as CR
    e.lire("mission", mission_ref)
    g = graphe(e)
    aval = [b for b in g["blocs"][1:] if b != mission_ref and CR.atteignabilite(g, mission_ref, b)["vraie"]]
    return {"mission_ref": mission_ref, "aval": aval, "immediats": [b for b in aval if CR.succession(g, mission_ref, b)["vraie"]], "routes": {b: CR.atteignabilite(g, mission_ref, b)["preuves"] for b in aval}, "sans_autre_route": [b for b in aval if CR.domine(g, mission_ref, b)]}


def recu(s, q, e, mission_ref):
    """Reçu relisible d'une mission : versions chaînées, étapes, travailleurs, mandats successifs. Tout est relu et revérifié ici."""
    vs, ins = e.versions("mission", mission_ref) or [e.lire("mission", mission_ref)], e.versions("ordonnancement", mission_ref)
    m = vs[-1]["corps"]
    corps = {"mission_ref": mission_ref, "etat": m["etat"], "versions": len(vs), "tete": vs[-1]["sha"], "version_workflow": m["version_workflow"], "etapes": {k: {x: v.get(x) for x in ("etat", "sortie_sha256", "entree_sha256", "definition_sha256", "travailleur", "approbation", "motif")} for k, v in m["resultats"].items()},
             "prises": sum(bool(v["corps"]["en_cours"]) for v in vs), "mandats": [{"version": x["version"], "etat": x["corps"]["etat"], "auteur": x["auteur"], "expire": x["corps"]["expire"], "interruptions": x["corps"]["interruptions"], "quarantaine": x["corps"]["quarantaine"]} for x in ins], "natif": s._projection(m)["current_state"], **AUTORITE_ORDONNANCEUR}
    return {**corps, "recu_sha256": sha(corps), "portee": "relu dans ce magasin ; une réécriture complète du fichier demande un témoin extérieur"}


OPERATIONS = {
    "ordonnanceur.confier": (confier, "PILOTER", ("mission_ref",), ("priorite", "apres", "duree_h")),
    "ordonnanceur.retirer": (retirer, "PILOTER", ("mission_ref",), ()),
    "ordonnanceur.reconcilier": (reconcilier, "PILOTER", ("mission_ref", "motif"), ()),
    "ordonnanceur.etat": (etat, "LIRE", (), ()),
    "ordonnanceur.impact": (impact, "LIRE", ("mission_ref",), ()),
    "ordonnanceur.recu": (recu, "LIRE", ("mission_ref",), ())}


# ───────────── travailleur ─────────────
class Travailleur:
    def __init__(self, service, ident: str | None = None, *, strategie: str = "EQUITABLE", bail_s: float = BAIL_S, organisations: list[str] | None = None):
        if strategie not in STRATEGIES:
            raise Refus("STRATEGIE_INCONNUE", 400, list(STRATEGIES))
        self.s, self.id, self.strategie, self.bail_s, self.orgs = service, ident or "travailleur:" + secrets.token_hex(4), strategie, bail_s, organisations
        self.servis: dict[str, int] = {}                                        # étapes lancées par organisation : base de l'équité
        self.pause: dict[str, float] = {}                                       # organisation dont le quota est épuisé → heure de réessai
        self.faits, self.incidents, self.depuis = 0, [], iso(service.horloge())

    # ── choisir ──
    def _durees(self, e) -> dict[str, float]:
        out: dict[str, list] = {}
        for x in e.lister("mesure"):
            out.setdefault(x["corps"]["fonction"], []).append(x["corps"]["duree_s"])
        return {k: sorted(v)[len(v) // 2] for k, v in out.items()}

    def _candidates(self) -> list[tuple]:
        now, out = self.s.horloge().timestamp(), []
        for org in self.orgs or self.s.magasin.organisations("ordonnancement"):
            if self.pause.get(org, 0) > now:
                continue
            e = self.s.espace(org, self.id)
            try:
                vue = _cliche(self.s, e)
                t, oo = _table(self.s, e, vue), vue["org"]
                d = self._durees(e) if self.strategie == "COURTE" else {}
            except Refus as exc:                                               # une organisation illisible n'arrête pas les autres
                self._incident(org, None, exc)
                continue
            lims = {x["mission_ref"]: x.get("deadline_utc") or "9999" for x in oo["mission_extension"]["missions"]}
            for x in t:
                m, r = x["o"]["corps"], x["o"]["ref"]
                rend = x["situation"] == "ATTENTE_RESSOURCE" and m["etat"] == "BLOQUEE" and x["i"] and not mandat(self.s, e, r, x["i"], vue) and not any(self.s._droits_etape(e, oo, m, y) for y in _pretes(m))
                if x["situation"] not in PRENABLES and not rend or x["i"] is None or x["i"]["corps"]["etat"] != "ACTIF":
                    continue
                p, dep = -x["i"]["corps"]["priorite"], x["i"]["corps"]["depuis"]
                cle = {"EQUITABLE": (self.servis.get(org, 0), p, dep), "PRIORITE": (p, dep), "ANCIENNETE": (dep,), "ECHEANCE": (lims.get(r, "9999"), p, dep), "COURTE": (sum(d.get(y["fonction"], 1.0) for y in _pretes(m)), p, dep)}[self.strategie]
                out.append((cle, org, r, x, rend))
        return sorted(out, key=lambda x: (x[0], x[1], x[2]))

    def _incident(self, org, ref, exc) -> None:
        self.incidents = [*self.incidents, {"org": org, "mission_ref": ref, "code": exc.code, "a": iso(self.s.horloge())}][-20:]

    # ── agir au nom de la personne responsable, sans jamais se faire passer pour elle ──
    def _appelant(self, e, i: dict, bail: str | None = None):
        c = next((x for x in e.lister("client") if x["corps"]["acteur"] == i["corps"]["pilote"] and x["corps"]["etat"] == "ACTIF"), None)
        droits = tuple(d for d in (c["corps"]["droits"] if c else ()) if d in ("LIRE", "PILOTER"))
        return _sv().Appelant(e.org, i["corps"]["pilote"], droits, "SCHEDULER", f"ORDONNANCEUR:{self.id}:mandat-v{i['version']}", None, bail, self.id)

    def _noter(self, e, ref: str, **v) -> None:
        o = e.lire("ordonnancement", ref)
        e.ecrire("ordonnancement", ref, {**o["corps"], **v}, attendu=o["version"])

    def tour(self) -> str | None:
        """Au plus une opération. Rend ce qui a été fait, ou None si rien n'est admissible."""
        for _, org, ref, x, rend in self._candidates():
            try:
                if r := self._traiter(self.s.espace(org, self.id), ref, x, rend):
                    self.faits += 1
                    return f"{org} {ref} {r}"
            except Refus as exc:
                if exc.code in ("MISSION_DEJA_PRISE", "CONFLIT_DE_VERSION", "EXECUTION_DEJA_EN_COURS", "EXECUTION_PEUT_ETRE_ACTIVE") or exc.code.startswith(("RESSOURCE_OCCUPEE", "MANDAT_ORDONNANCEUR")):
                    continue                                                   # un autre travailleur, ou un droit retiré entre-temps : on passe, on relira
                self._incident(org, ref, exc)
                if exc.code.startswith("QUOTA_DEPASSE"):
                    self.pause[org] = self.s.horloge().timestamp() + 10
                elif exc.code in ("MISSION_NATIVE_ALTEREE", "OBJET_ALTERE", "HISTORIQUE_ROMPU", "HOLD_NATIF_REFUSE"):
                    self._noter(self.s.espace(org, self.id), ref, quarantaine={"motif": exc.code, "a": self.s._at()})
                elif exc.code == "ETAT_A_RECUPERER":
                    e = self.s.espace(org, self.id)
                    return f"{org} {ref} {self._recuperer(e, ref, e.lire('ordonnancement', ref))}"
        return None

    def _recuperer(self, e, ref, i) -> str:
        """État incertain : l'état natif fait foi, rien n'est deviné. Trop d'interruptions de suite : quarantaine, une personne décide."""
        r = self.s.appeler(self._appelant(e, i), "mission.recuperer", {"mission_ref": ref})["resultat"]
        n = i["corps"]["interruptions"] + 1
        self._noter(e, ref, interruptions=n, repris_version=r["version"], quarantaine={"motif": f"INTERROMPUE_{n}_FOIS", "constat": r["constat"], "a": self.s._at()} if n >= INTERRUPTIONS_MAX else None)
        return "QUARANTAINE" if n >= INTERRUPTIONS_MAX else "RECUPEREE:" + ",".join(r["constat"])

    def _traiter(self, e, ref: str, x: dict, rend: bool) -> str | None:
        s, i = self.s, x["i"]
        if x["situation"] == "INTERROMPUE":                                    # le bail est rendu APRÈS l'écriture du résultat : version inchangée et bail absent, c'est bien une interruption
            o = e.lire("mission", ref)
            return self._recuperer(e, ref, i) if o["version"] == x["o"]["version"] and situation(s, e, o, i, e.baux())[0] == "INTERROMPUE" else None
        if rend:                                                              # seule la ressource manquait ; elle est revenue et tous les droits tiennent
            s.appeler(self._appelant(e, i), "mission.reprendre", {"mission_ref": ref})
            return "RESSOURCE_RETROUVEE"
        m, choix, besoin = x["o"]["corps"], [], {}
        import obsidia_p1_resource_holders_v1 as RH
        cap = RH.capacites(e, s._org(e)["corps"]["organisation"], s._at())
        pris = {}
        for b in e.baux():
            if b["genre"] == "ressource":
                pris[b["ref"]] = pris.get(b["ref"], 0) + b["quantite"]
        pretes = _pretes(m)
        for t in pretes:                                                       # n'emporter que ce qui tient ENSEMBLE dans la capacité observée, déduction faite de ce que les autres ont pris
            v = {r: q["quantite"] for r, q in (t.get("ressources") or {}).items()}
            if len(choix) < 3 and all(besoin.get(r, 0) + pris.get(r, 0) + q <= cap.get(r, 0) + 1e-9 for r, q in v.items()):
                choix.append(t["id"])
                for r, q in v.items():
                    besoin[r] = besoin.get(r, 0) + q
        if pretes and not choix and all(all(q["quantite"] <= cap.get(r, 0) for r, q in (t.get("ressources") or {}).items()) for t in pretes):
            return None                                                        # occupée par une autre mission : on attend
        bail = e.prendre(ref, self.id, self.bail_s, {r: (q, cap.get(r, 0)) for r, q in besoin.items()})
        if e.lire("mission", ref)["version"] != x["o"]["version"]:              # un autre a avancé la mission entre la lecture et la prise
            e.liberer(bail)
            return None
        stop = threading.Event()

        def garder():
            while not stop.wait(self.bail_s / 4):
                try:
                    if not e.prolonger(bail, self.bail_s):
                        return
                except Exception:  # noqa: BLE001 — base occupée : on réessaie au battement suivant ; sans prolongation, le bail expire et la mission est récupérée
                    continue
        f = threading.Thread(target=garder, daemon=True)
        f.start()
        try:
            r = s.appeler(self._appelant(e, i, bail), "mission.avancer", {"mission_ref": ref, "etapes_max": 1, **({"etapes": choix} if choix else {})})["resultat"]
        except Refus as exc:
            if exc.code != "ETAPE_NON_ADMISSIBLE":
                raise
            return None
        finally:
            stop.set()
            f.join()
            e.liberer(bail)
        self.servis[e.org] = self.servis.get(e.org, 0) + 1
        return r["etat"]

    # ── vivre ──
    def _battre(self, **x) -> bool:
        return self.s.magasin.battre(self.id, {"strategie": self.strategie, "depuis": self.depuis, "pid": os.getpid(), "faits": self.faits, "incidents": self.incidents[-5:], "servis": self.servis, **x}, self.s.horloge().timestamp())

    def boucle(self, *, duree_max_s: float = 8 * 3600, inactif_max_s: float | None = None) -> dict:
        """Tourne jusqu'à l'arrêt demandé, la durée maximale ou l'inactivité. Sans travail : attend un changement du magasin, sans relire les missions."""
        t0 = dernier = bat = time.monotonic()
        motif, stop, reveils, tours = None, self._battre(), 0, 0
        while motif is None:
            now = time.monotonic()
            if now - bat >= BATTEMENT_S:
                stop, bat = self._battre(), now
            if stop:
                motif = "ARRET_DEMANDE"
            elif now - t0 >= duree_max_s:
                motif = "DUREE_MAXIMALE"
            elif inactif_max_s is not None and now - dernier >= inactif_max_s:
                motif = "INACTIVITE"
            else:
                rep = self.s.magasin.repere()
                tours += 1
                if self.tour():
                    dernier = time.monotonic()
                    continue
                fin = time.monotonic() + BATTEMENT_S                            # au plus tard au battement suivant : un délai ou un bail a pu expirer entre-temps
                while time.monotonic() < fin and self.s.magasin.repere() == rep and (inactif_max_s is None or time.monotonic() - dernier < inactif_max_s):
                    time.sleep(0.25)
                    reveils += 1
                stop = self._battre()
        self._battre(fin=motif)
        return {"travailleur": self.id, "motif": motif, "faits": self.faits, "tours": tours, "reveils": reveils, "duree_s": round(time.monotonic() - t0, 2), "cpu_s": round(time.process_time(), 2), "incidents": self.incidents}


# ───────────── exploitation du poste ─────────────
def demarrer(dossier: Path, base: Path | None = None, *, nombre: int = 1, strategie: str = "EQUITABLE", duree_max_s: float = 8 * 3600, inactif_max_s: float | None = None, bail_s: float = BAIL_S) -> list[dict]:
    """Processus détachés, bornés dans le temps. Aucun service système n'est installé."""
    if not 1 <= nombre <= 4 or strategie not in STRATEGIES or not 0 < duree_max_s <= 24 * 3600:
        raise Refus("DEMARRAGE_INVALIDE", 400, "1 à 4 travailleurs, 24 h au plus, stratégie connue")
    logs, out = Path(dossier) / "ordonnanceur", []
    logs.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    for _ in range(nombre):
        ident = "travailleur:" + secrets.token_hex(4)
        cmd = [sys.executable, str(Path(__file__).resolve()), "--dossier", str(dossier), "--id", ident, "--strategie", strategie, "--duree-max", str(duree_max_s), "--bail", str(bail_s), *(["--base", str(base)] if base else []), *(["--inactif-max", str(inactif_max_s)] if inactif_max_s is not None else [])]
        with open(logs / (ident.split(":")[1] + ".log"), "ab") as f:
            p = subprocess.Popen(cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL, env=env, cwd=str(Path(__file__).resolve().parent), **({"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}))
        out.append({"id": ident, "pid": p.pid, "processus": p})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Travailleur de l'ordonnanceur P1 (laboratoire, borné dans le temps).")
    ap.add_argument("--dossier", required=True), ap.add_argument("--base"), ap.add_argument("--id"), ap.add_argument("--strategie", default="EQUITABLE")
    ap.add_argument("--duree-max", type=float, default=8 * 3600), ap.add_argument("--inactif-max", type=float), ap.add_argument("--bail", type=float, default=BAIL_S)
    a = ap.parse_args()
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "scripts")]
    from obsidia_p1_client_service_v1 import Service
    from obsidia_p1_scheduler_v1 import Travailleur as T                       # la même classe que celle importée par le service, pas celle de __main__
    r = T(Service(a.dossier, magasin=a.base), a.id, strategie=a.strategie, bail_s=a.bail).boucle(duree_max_s=a.duree_max, inactif_max_s=a.inactif_max)
    print(canon(r), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
