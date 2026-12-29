"""P1-FUNCTIONAL-01 : service client natif — identités, organisations isolées, missions, approbations humaines, workflows (lots F1, F2, F3).

NON SOUVERAIN. L'API et la CLI appellent la même fonction `Service.appeler` : mêmes contrôles, mêmes quotas, même journal.
Une approbation humaine ne vaut que pour l'étape exacte qu'elle décrit ; elle n'est ni un ticket KX108, ni un PRE ALLOW. Aucun effet réel.
Identités de LABORATOIRE (BUILD06) : elles prouvent la possession d'une clé d'essai, pas une identité civile.
"""
from __future__ import annotations

import copy
import dataclasses
import re
import secrets
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import obsidia_p1_business_domains_v1 as MD
import obsidia_p1_governance_depth_v1 as D
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_operation_v1 as EX
import obsidia_p1_resource_holders_v1 as RH
import obsidia_p1_resources_v1 as R
import obsidia_p1_scheduler_v1 as OR
import obsidia_p1_workflow_functions_v1 as WF
import obsidia_product_client_identity_v1 as I
from obsidia_p1_service_store_v1 import QUOTAS_DEFAUT, Espace, Magasin, Refus, canon, iso, sha

AUTORITE = {"decision_authority": "KX108_ONLY", "execution_authorized": False, "action_ticket_issued": False}
AUDIENCE = "obsidia:p1:client-service"
DROITS = ("LIRE", "ORGANISER", "PILOTER", "AVISER", "APPROUVER")
OPTIONS = ["APPROUVER", "REFUSER", "REPRENDRE_POUR_MODIFICATION"]
DUREE_DEMANDE_H, BAIL_S, SORTIE_MAX = 24, 900, 400_000
SOUS_ACCORD = ("effet.demander", "proposition.presenter")                    # jamais sans l'accord d'une personne
_REF = re.compile(r"^[a-z][a-z0-9_.:-]{0,120}$")
_INTERDITS = {"allow", "authorized", "execution_authorized", "authority_granted", "permission_granted", "sovereign_allow", "pre_allow", "organisation_ref", "organization_ref"}


@dataclass(frozen=True)
class Appelant:
    org: str
    acteur: str
    droits: tuple
    genre: str                                                                # NATURAL_PERSON, AI_AGENT, …
    authentification: str                                                     # IDENTITE_DE_LABORATOIRE ou OPERATEUR_LOCAL
    principal: str | None = None
    bail: str | None = None                                                   # renseignés par l'ordonnanceur seulement
    travailleur: str | None = None
    emetteur: str | None = None                                               # émetteur de l'identité, pour la revérifier pendant une mission longue


def _empreinte(v) -> str | None:
    """None : cette valeur n'a pas d'écriture canonique (nombre non fini, caractère isolé, imbrication excessive)."""
    try:
        return sha(v if not isinstance(v, str) else [v])
    except (ValueError, TypeError, RecursionError):
        return None


def _lisible(v) -> str:
    return str(v).encode("utf-8", "replace").decode("utf-8")


def _bm():
    from scripts import obsidia_bounded_mission_v0 as M
    return M


class Service:
    def __init__(self, dossier: str | Path, *, magasin: str | Path | None = None, horloge=None):
        self.dossier = Path(dossier)
        self.magasin = Magasin(magasin or self.dossier / "service.db")
        self.horloge = horloge or (lambda: datetime.now(timezone.utc))
        self._natives, self._sessions, self._verrou = I.InMemoryLabSessionStore(), {}, threading.Lock()
        self._porte = None

    # ═════════ exploitation locale (jamais exposée par l'API) ═════════
    def espace(self, org: str, auteur: str) -> Espace:
        if not _REF.match(org or ""):
            raise Refus("ORGANISATION_INVALIDE", 400)
        return Espace(self.magasin, org, auteur, self.horloge)

    def faire_confiance(self, contexte: dict, revocations: dict) -> None:
        if set(contexte) != I._TRUST_FIELDS or contexte.get("production_trust") is not False or contexte.get("environment") != I.LAB_CONTEXT or not str(contexte.get("issuer_ref")).startswith("lab:"):
            raise Refus("CONTEXTE_DE_CONFIANCE_INVALIDE", 400)
        self.magasin.enregistrer_confiance(contexte)
        self.actualiser_revocations(revocations)

    def actualiser_revocations(self, liste: dict) -> None:
        c = self.magasin.confiance(str(liste.get("issuer_ref")))
        if c is None:
            raise Refus("EMETTEUR_INCONNU", 404)
        corps = {k: v for k, v in liste.items() if k != "signature_b64"}
        if set(liste) != I._REVOCATION_FIELDS or not I._verify(c[0]["issuer_public_key_b64"], I.canonical_bytes(corps), liste["signature_b64"]):
            raise Refus("LISTE_DE_REVOCATION_INVALIDE", 400)
        self.magasin.enregistrer_revocations(liste)

    def inscrire(self, org: str, principal: str, acteur: str, droits: list[str], *, actif: bool = True) -> dict:
        if set(droits) - set(DROITS) or not _REF.match(acteur):
            raise Refus("INSCRIPTION_INVALIDE", 400)
        e = self.espace(org, "operateur:local")
        a = e.trouver("client", principal)
        r = e.ecrire("client", principal, {"acteur": acteur, "droits": sorted(droits), "etat": "ACTIF" if actif else "RETIRE"}, attendu=a["version"] if a else 0)
        e.journaliser({"authentification": "OPERATEUR_LOCAL", "action": "client.inscrire", "objet": principal, "resultat": r["corps"]["etat"], "detail": r["sha"]})
        return r

    def fixer_quotas(self, org: str, **q) -> dict:
        if set(q) - set(QUOTAS_DEFAUT) or any(type(v) is not int or v < 0 for v in q.values()):
            raise Refus("QUOTAS_INVALIDES", 400)
        e = self.espace(org, "operateur:local")
        a = e.trouver("quotas", "quotas")
        r = e.ecrire("quotas", "quotas", {**e.quotas(), **q}, attendu=a["version"] if a else 0)
        e.journaliser({"authentification": "OPERATEUR_LOCAL", "action": "quotas.fixer", "objet": "quotas", "resultat": "OK", "detail": r["sha"]})
        return r

    def operateur(self, org: str, acteur: str) -> Appelant:
        """CLI : la personne qui tient le poste. Elle agit au nom d'un acteur INSCRIT, avec ses droits ; ce n'est pas une authentification, et le journal le dit."""
        e = self.espace(org, acteur)
        cs = [x for x in e.lister("client") if x["corps"]["acteur"] == acteur and x["corps"]["etat"] == "ACTIF"]
        if not cs:
            raise Refus("ACCES_REFUSE", 403)
        rev = self.magasin.revoques()
        c = next((x for x in cs if x["ref"] not in rev), None)
        if c is None:                                                         # une identité révoquée par son émetteur ne sert pas davantage depuis le poste
            raise Refus("IDENTITE_REVOQUEE", 401)
        return Appelant(org, acteur, tuple(c["corps"]["droits"]), self._genre(e, acteur), "OPERATEUR_LOCAL", c["ref"])

    # ═════════ identité et sessions ═════════
    def defi(self, source: str | None = None) -> dict:
        if source is not None:
            self.magasin.admettre_source(source, self.horloge().timestamp())
        d = secrets.token_urlsafe(32)
        self.magasin.emettre_defi(d, self.horloge().timestamp())
        return {"defi": d, "audience": AUDIENCE, "expire_dans_s": 120}

    def _confiance_courante(self, emetteur: str, principal: str | None) -> tuple[dict, dict]:
        c = self.magasin.confiance(emetteur)
        if c is None or c[1] is None:
            raise Refus("IDENTITE_REFUSEE", 401)
        rev, maintenant = c[1], iso(self.horloge())
        if not I._time(rev["issued_utc"]) <= I._time(maintenant) < I._time(rev["expires_utc"]):
            raise Refus("LISTE_DE_REVOCATION_PERIMEE", 401)                    # sans liste à jour, on ne suppose pas l'identité encore valable
        if principal in rev["revoked_principal_refs"]:
            raise Refus("IDENTITE_REVOQUEE", 401)
        return c

    def ouvrir_session(self, preuve: dict) -> dict:
        cred = preuve.get("credential") if isinstance(preuve, dict) else None
        if not isinstance(cred, dict) or _empreinte(preuve) is None:
            raise Refus("IDENTITE_REFUSEE", 401)
        ctx, rev = self._confiance_courante(str(cred.get("issuer_ref")), None)
        maintenant = self.horloge()
        v = I.verify_lab_identity(preuve, ctx, rev, reference_time_utc=iso(maintenant), qualification_mode=True)
        if v["identity_status"] == "REVOKED_IDENTITY":                        # dit seulement à qui vient de prouver sa clé : un inconnu n'apprend pas qui est révoqué
            raise Refus("IDENTITE_REVOQUEE", 401)
        if v["identity_status"] != "VERIFIED_LAB_IDENTITY" or v["audience"] != AUDIENCE:
            raise Refus("IDENTITE_REFUSEE", 401, v.get("reason") or "AUDIENCE")
        self.magasin.consommer_defi(preuve["challenge"], maintenant.timestamp())
        if (x := self.magasin.meta("restauration")) and x["etat"] != "RECONNUE":        # les révocations d'un état ancien ne font pas foi
            raise Refus("ETAT_RESTAURE_NON_RECONNU", 409, "aucune session d'identité tant que cet état n'est pas reconnu")
        org, principal = v["organization_ref_in_proof"], v["principal_ref"]
        if org not in v["organization_refs"] or not _REF.match(org):
            raise Refus("ACCES_REFUSE", 403)
        e = self.espace(org, principal)
        c = e.trouver("client", principal)
        lie = c and any(b["organization_ref"] == org and b["actor_ref"] == c["corps"]["acteur"] for b in v["actor_bindings"])
        if not lie or c["corps"]["etat"] != "ACTIF":
            raise Refus("ACCES_REFUSE", 403)                                   # même réponse pour une organisation inexistante
        e.compter("ouvertures_par_minute", 60, e.quotas()["ouvertures_par_minute"])      # chaque ouverture est journalisée : le rythme en est borné
        with self._verrou:
            for k in [k for k, s in self._sessions.items() if I._time(s["expire"]) <= maintenant]:
                del self._sessions[k]
            s = self._natives.open_session(v, requested_organization_ref=org, snapshot_reference=c["sha"], reference_time_utc=iso(maintenant))
            if s["status"] != "SESSION_OPEN_LAB_ONLY":
                raise Refus("SESSION_REFUSEE", 401, s.get("reason"))
            s = s["session"]
            try:
                e.occuper_session(s["session_ref"], I._time(s["expires_utc"]).timestamp(), maintenant.timestamp(), e.quotas()["sessions"])
            except Refus:
                self._natives.invalidate(s["session_ref"])
                raise
            self._sessions[s["session_ref"]] = {"org": org, "principal": principal, "emetteur": cred["issuer_ref"], "genre": v["principal_kind"], "expire": s["expires_utc"]}
        e.journaliser({"authentification": "IDENTITE_DE_LABORATOIRE", "action": "session.ouvrir", "objet": principal, "resultat": "OK", "detail": sha(s["session_ref"])})
        return {"session": s["session_ref"], "expire": s["expires_utc"], "organisation": org, "acteur": c["corps"]["acteur"], "droits": c["corps"]["droits"], **AUTORITE}

    def appelant(self, session: str) -> Appelant:
        """Réévalué à CHAQUE requête : session, révocation, inscription."""
        s = self._sessions.get(session or "")
        if s is None:
            raise Refus("SESSION_ABSENTE", 401)
        self._confiance_courante(s["emetteur"], s["principal"])
        c = self.espace(s["org"], s["principal"]).trouver("client", s["principal"])
        r = self._natives.inspect_session(session, organization_ref=s["org"], snapshot_reference=c["sha"] if c else "", reference_time_utc=iso(self.horloge()))
        if r["status"] != "SESSION_ACTIVE_LAB_ONLY" or c["corps"]["etat"] != "ACTIF":
            raise Refus(r["status"] if r["status"] != "SESSION_ACTIVE_LAB_ONLY" else "SESSION_INVALID", 401)
        return Appelant(s["org"], c["corps"]["acteur"], tuple(c["corps"]["droits"]), s["genre"], "IDENTITE_DE_LABORATOIRE", s["principal"], emetteur=s["emetteur"])

    def _encore_admis(self, q: Appelant, e: Espace) -> None:
        """Relu avant chaque étape d'une mission longue : un retrait décidé pendant l'exécution compte pour la suivante."""
        if q.emetteur:
            self._confiance_courante(q.emetteur, q.principal)
        elif q.principal in self.magasin.revoques():
            raise Refus("IDENTITE_REVOQUEE", 401)
        c = e.trouver("client", q.principal) if q.principal else None
        if c is None or c["corps"]["etat"] != "ACTIF" or c["corps"]["acteur"] != q.acteur or "PILOTER" not in c["corps"]["droits"]:
            raise Refus("DROIT_RETIRE_PENDANT_LA_MISSION", 403)

    def fermer_session(self, session: str) -> dict:
        self._natives.invalidate(session)
        if s := self._sessions.pop(session, None):
            self.espace(s["org"], s["principal"]).liberer_session(session)
        return {"session": "FERMEE"}

    def fermer(self) -> int:
        """Libère à l'arrêt propre les places des sessions en mémoire de cette instance, sans toucher aux autres processus ni aux journaux."""
        n = 0
        with self._verrou:
            sessions = list(self._sessions.items())
            self._sessions.clear()
        for sid, s in sessions:
            self._natives.invalidate(sid)
            self.espace(s["org"], s["principal"]).liberer_session(sid)
            n += 1
        return n

    # ═════════ entrée unique ═════════
    def appeler(self, q: Appelant, operation: str, entree: dict | None = None) -> dict:
        entree = {} if entree is None else entree
        e = self.espace(q.org, q.acteur)
        empreinte = _empreinte(entree)
        trace = {"authentification": q.authentification, "action": _lisible(operation)[:60], "objet": _lisible((entree if isinstance(entree, dict) else {}).get("mission_ref") or (entree if isinstance(entree, dict) else {}).get("demande_ref") or "")[:121]}
        try:
            quotas = e.quotas()
            if q.principal:                                                   # d'abord l'identité : son excès n'entame pas la part de l'organisation
                try:
                    e.compter("requetes_par_minute_par_identite:" + q.principal, 60, quotas["requetes_par_minute_par_identite"])
                except Refus as exc:
                    raise Refus("QUOTA_DEPASSE:requetes_par_minute_par_identite", exc.http) from None
            e.compter("requetes_par_minute", 60, quotas["requetes_par_minute"])          # compté avant tout contrôle : un refus consomme aussi
        except Refus as exc:
            raise Refus(exc.code, exc.http)                                    # non journalisé : le dépassement ne doit pas remplir le journal
        try:
            if empreinte is None:                                             # avant toute action : ce qui ne peut pas être tracé n'est pas exécuté
                raise Refus("ENTREE_NON_REPRESENTABLE", 400)
            if operation not in OPERATIONS:
                raise Refus("OPERATION_INCONNUE", 404)
            f, droit, requis, permis = OPERATIONS[operation]
            if droit != "LIRE" and e.longueur_journal() >= quotas["journal_entrees"]:
                try:                                                          # un refus tracé par heure, les autres comptés : rien n'est effacé
                    e.compter("journal_plein", 3600, 1)
                except Refus:
                    raise Refus("QUOTA_DEPASSE:journal", 429) from None
                e.journaliser({**trace, "resultat": "REFUS:QUOTA_DEPASSE:journal", "detail": empreinte})
                raise Refus("QUOTA_DEPASSE:journal", 429)
            if not isinstance(entree, dict) or set(entree) - {*requis, *permis} or set(entree) & _INTERDITS:
                raise Refus("ENTREE_INVALIDE", 400, sorted(set(entree) - {*requis, *permis}) if isinstance(entree, dict) else None)
            if manque := [k for k in requis if entree.get(k) in (None, "")]:
                raise Refus("ENTREE_INCOMPLETE", 400, manque)
            if droit != "LIRE" and (x := self.magasin.meta("restauration")) and x["etat"] != "RECONNUE":
                raise Refus("ETAT_RESTAURE_NON_RECONNU", 409, "une restauration technique ne prouve pas que cet état est l'état courant légitime")
            if droit not in q.droits:
                raise Refus("DROIT_ABSENT:" + droit, 403)
            r = f(self, q, e, **copy.deepcopy(entree))
        except Refus as exc:
            if exc.code == "QUOTA_DEPASSE:journal":
                raise
            e.journaliser({**trace, "resultat": "REFUS:" + exc.code, "detail": empreinte if isinstance(entree, dict) else None})
            raise
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError) as exc:       # déclaration malformée : refus propre, sans trace interne
            e.journaliser({**trace, "resultat": "REFUS:DECLARATION_INVALIDE", "detail": empreinte})
            raise Refus("DECLARATION_INVALIDE", 400, _lisible(f"{type(exc).__name__}:{str(exc)[:160]}")) from exc
        h = e.journaliser({**trace, "resultat": "OK", "detail": empreinte})
        return {"statut": "OK", "operation": operation, "resultat": r, "journal": h, **AUTORITE}

    # ═════════ organisations ═════════
    def _at(self) -> str:
        return iso(self.horloge())

    def _org(self, e: Espace) -> dict:
        return e.lire("organisation", "organisation")

    def _genre(self, e: Espace, acteur: str) -> str:
        o = e.trouver("organisation", "organisation")
        return next((a["actor_kind"] for a in o["corps"]["organisation"]["actor_assignment_extension"]["actors"] if a["actor_ref"] == acteur), "UNKNOWN") if o else "UNKNOWN"

    def _actifs(self, org: dict) -> set[str]:
        return {a["actor_ref"] for a in D._actives(D._affectations(org, self._at()))}

    def org_deposer(self, q, e, organisation):
        from obsidia_product_admin_journey_v1 import JourneyError, build_profiles
        try:
            build_profiles(organisation, self._at())
        except JourneyError as exc:
            raise Refus("ORGANISATION_REFUSEE", 400, str(exc)) from exc
        if {organisation[k]["organization_id"] for k in ("company_model_snapshot", "actor_assignment_extension", "organization_lifecycle_extension", "mission_extension")} != {q.org}:
            raise Refus("ORGANISATION_D_UN_AUTRE_ESPACE", 403)
        d, _ = N.dossiers_missions(organisation, self._at())
        if not d["conforme"]:
            raise Refus("ORGANISATION_REFUSEE", 400, d["raisons"])
        if organisation["organization_lifecycle_extension"]["transitions"]:
            raise Refus("TRANSITIONS_A_DECLARER_PAR_EVOLUTION", 400)
        r = e.ecrire("organisation", "organisation", {"organisation": organisation, "transitions": [], "tete": D.historique([])["head_hash"], "a": self._at()}, attendu=0)
        return {"version": 1, "sha256": r["sha"]}

    def org_lire(self, q, e, version=None):
        r = e.lire("organisation", "organisation", version)
        return {"version": r["version"], "a": r["a"], "sha256": r["sha"], **r["corps"], "acteurs_actifs": sorted(self._actifs(r["corps"]["organisation"]))}

    def org_historique(self, q, e):
        return [{"version": x["version"], "a": x["a"], "auteur": x["auteur"], "sha256": x["sha"], "transitions": len(x["corps"]["transitions"])} for x in e.versions("organisation", "organisation")]

    def org_evoluer(self, q, e, transitions, missions=None):
        """Transitions déjà en vigueur → projection native → contrôles d'évolution et d'obligations → nouvelle version. L'ancienne reste lisible."""
        o, at = self._org(e), self._at()
        avant, passe = o["corps"]["organisation"], o["corps"]["transitions"]
        if any(I._time(t.get("effective_at_utc")) is None or I._time(t["effective_at_utc"]) > self.horloge() for t in transitions):
            raise Refus("TRANSITION_PAS_ENCORE_EN_VIGUEUR", 409)
        annonce = D.materialiser(avant, at, transitions=transitions)
        apres = D.materialiser(annonce, at, missions=missions, transitions=[])
        if {apres[k]["organization_id"] for k in ("actor_assignment_extension", "mission_extension")} != {q.org}:
            raise Refus("ORGANISATION_D_UN_AUTRE_ESPACE", 403)
        prec = {"organisation": annonce, "transitions": passe + transitions, "tete": None, "at": o["corps"]["a"]}
        h0, h1 = D.historique(passe), D.historique(passe + transitions)
        if [x["entry_hash"] for x in h1["entries"][:len(passe)]] != [x["entry_hash"] for x in h0["entries"]]:
            raise Refus("HISTOIRE_REECRITE", 409)
        ev = D.evolution(prec, apres, at)
        ob = D.obligations(prec, apres, at, "jurisdiction:" + q.org.replace(":", "-"))
        if raisons := [*(ev.get("raisons") or []), *(ob.get("raisons") or [])]:
            raise Refus("EVOLUTION_REFUSEE", 409, raisons)
        r = e.ecrire("organisation", "organisation", {"organisation": apres, "transitions": passe + transitions, "tete": h1["head_hash"], "a": at}, attendu=o["version"])
        return {"version": r["version"], "sha256": r["sha"], "signalements": ev.get("signalements"), "missions_a_revoir": self._missions_a_revoir(e, apres)}

    def _missions_a_revoir(self, e, org) -> list:
        """Effet réel du changement : les étapes restantes dont les droits ne tiennent plus."""
        out = []
        for m in e.lister("mission"):
            if m["corps"]["etat"] not in FINAUX:
                for t in m["corps"]["workflow"]["etapes"]:
                    if t["id"] not in m["corps"]["resultats"] and (x := self._droits_etape(e, org, m["corps"], t)):
                        out.append({"mission_ref": m["ref"], "etape": t["id"], "raisons": x})
        return out

    # ═════════ droits d'une étape, recalculés à chaque fois ═════════
    def _mission_declaree(self, org: dict, ref: str) -> dict:
        m = next((x for x in org["mission_extension"]["missions"] if x["mission_ref"] == ref), None)
        if m is None:
            raise Refus("MISSION_NON_DECLAREE", 404)
        return m

    def _droits_etape(self, e, org, m, t) -> list[str]:
        at, now, out = self._at(), self.horloge(), []
        d = next((x for x in org["mission_extension"]["missions"] if x["mission_ref"] == m["mission_ref"]), None)
        if d is None or d.get("document_state") in ("CLOSED_DECLARED", "ARCHIVED_DOCUMENTARY"):
            return ["MISSION_PLUS_DECLAREE"]
        actifs = self._actifs(org)
        if d.get("lead_actor_ref") not in actifs:
            out.append("RESPONSABLE_INACTIF")
        if t["acteur"] not in actifs:
            out.append("ACTEUR_INACTIF:" + t["acteur"])
        if t["acteur"] not in {d.get("lead_actor_ref"), *d.get("candidate_actor_refs", [])}:
            out.append("ACTEUR_HORS_MISSION:" + t["acteur"])
        if t.get("delegation"):
            g = next((x for x in org["mission_extension"]["delegation_candidates"] if x["delegation_ref"] == t["delegation"]), None)
            de, a = (I._time(g.get(k)) if g else None for k in ("valid_from_utc", "expires_utc"))
            if g is None or g["mission_ref"] != m["mission_ref"] or g["delegatee_ref"] != t["acteur"]:
                out.append("DELEGATION_ABSENTE:" + t["delegation"])
            elif de is None or a is None or not de <= now < a:
                out.append("DELEGATION_HORS_DELAI:" + t["delegation"])
            elif not {g["assignor_ref"], g["delegatee_ref"]} <= actifs:
                out.append("DELEGATION_SANS_PARTIE_ACTIVE:" + t["delegation"])
        if t.get("ressources"):
            f, _ = R.fenetres(RH.vue(e, org, at), at)
            for r, b in t["ressources"].items():
                if R._capacite(f.get(r, []), 0) < b["quantite"]:
                    out.append("RESSOURCE_INDISPONIBLE:" + r)
        return out + MD.droits(org, at, t) + EX.droits(e, t)

    # ═════════ missions ═════════
    def _workflow(self, org, declaree, w) -> dict:
        ids = [t.get("id") for t in w.get("etapes", [])]
        if not ids or len(ids) > 40 or len(set(ids)) != len(ids) or not all(isinstance(i, str) and _REF.match(i) for i in ids):
            raise Refus("WORKFLOW_INVALIDE", 400, "identifiants")
        for t in w["etapes"]:
            if set(t) - {"id", "fonction", "entree", "depend_de", "acteur", "si", "approbation", "delegation", "ressources", "duree_supposee_h"}:
                raise Refus("WORKFLOW_INVALIDE", 400, "champ inconnu : " + t["id"])
            if t.get("fonction") not in WF.FONCTIONS:
                raise Refus("FONCTION_NON_AUTORISEE", 400, t.get("fonction"))
            t.setdefault("entree", {}), t.setdefault("depend_de", []), t.setdefault("acteur", declaree.get("lead_actor_ref"))
            if set(t["depend_de"]) - set(ids):
                raise Refus("DEPENDANCE_INCONNUE", 400, t["id"])
            lus = {x["$de"] for x in _renvois(t["entree"])} | ({t["si"]["de"]} if t.get("si") else set())
            if lus - set(t["depend_de"]):
                raise Refus("RENVOI_SANS_DEPENDANCE", 400, t["id"])
            if t["fonction"] in SOUS_ACCORD and not t.get("approbation"):
                raise Refus("EFFET_SANS_APPROBATION", 400, t["id"])
        from obsidia_product_mission_delegation_review_v1 import _toposort
        if not _toposort(ids, [(t["id"], x) for t in w["etapes"] for x in t["depend_de"]]):
            raise Refus("WORKFLOW_CYCLIQUE", 400)
        return {"etapes": w["etapes"]}

    def _pilote(self, q, org, ref) -> dict:
        d = self._mission_declaree(org, ref)
        if q.acteur not in self._actifs(org) or q.acteur != d.get("lead_actor_ref"):
            raise Refus("PILOTE_NON_RESPONSABLE", 403)
        return d

    def _natif(self, m) -> dict:
        base = self.dossier / "natif" / m["natif"]["dossier"]
        M = _bm()
        return {"M": M, "st": {"mission_store_dir": base / "missions", "hold_store_dir": base / "holds"}, "dec": base / "decisions", "wu": M._WU.IsolatedWorkUnit(**m["natif"]["unite"]), "id": m["natif"]["mission_id"]}

    def _creer_natif(self, m) -> dict:
        """Mission bornée native dans un dépôt de laboratoire neuf ; le suffixe aléatoire évite de confondre un reste d'interruption avec une mission."""
        M, dossier = _bm(), secrets.token_hex(8)
        base = self.dossier / "natif" / dossier
        depot, wt = base / "depot", base / "travail"
        depot.mkdir(parents=True)

        def g(*x):
            return subprocess.run(["git", *x], capture_output=True, text=True, check=True).stdout.strip()
        g("init", str(depot))
        g("-C", str(depot), "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid", "commit", "--allow-empty", "-m", "depot de laboratoire")
        s, b = g("-C", str(depot), "rev-parse", "HEAD"), "p1-" + dossier
        w = M._WU.create_isolated_work_unit(repo_root=depot, base_sha=s, branch_name=b, worktree_path=wt, work_unit_id=b, main_worktree_path=depot)
        c = M.create_bounded_mission(objective=m["mission_ref"], repository_identity="depot-labo-" + dossier, canonical_base_sha=s, branch_name=b, worktree_path=wt, main_worktree_path=depot,
                                     scope={"allowed_operation_shapes": ["APPLY_CANDIDATE_PATCH"], "allowed_target_paths": ["aucun-effet"], "max_actions": 1, "max_retries_per_action": 0}, human_mandate_reference="declaration:" + m["initiateur"], mission_store_dir=base / "missions", created_by="LAB_FIXTURE")
        if c["status"] != M.STATUS_MISSION_CREATED:
            raise Refus("MISSION_NATIVE_REFUSEE", 409, c.get("reason"))
        M.bind_work_unit(mission_id=c["mission_id"], work_unit=w["work_unit"], mission_store_dir=base / "missions")
        return {"dossier": dossier, "mission_id": c["mission_id"], "unite": {k: str(v) if isinstance(v, Path) else v for k, v in dataclasses.asdict(w["work_unit"]).items()}, "hold": None}

    def _projection(self, m) -> dict:
        n = self._natif(m)
        p = n["M"].project_mission(mission_id=n["id"], **n["st"])
        if p["status"] != n["M"].STATUS_PROJECTION_OK:
            raise Refus("MISSION_NATIVE_ALTEREE", 409, p.get("reason"))
        return p

    def _coherente(self, m) -> None:
        """Le magasin natif et le service racontent-ils la même chose ? Sinon : arrêt, jamais de supposition."""
        p = self._projection(m)
        tenue = p["current_state"] == "HELD"
        if tenue != (m["etat"] in TENUS) or (tenue and p["active_hold_id"] != (m["natif"]["hold"] or {}).get("id")):
            raise Refus("ETAT_A_RECUPERER", 409, {"service": m["etat"], "natif": p["current_state"]})

    def _tenir(self, m, genre, raison, question) -> dict:
        n = self._natif(m)
        h = n["M"].open_mission_hold(mission_id=n["id"], hold_type=genre, reason=raison, question_for_human=question, bounded_options=OPTIONS, **n["st"])
        if h["status"] != n["M"].STATUS_HOLD_OPENED:
            raise Refus("HOLD_NATIF_REFUSE", 409, h.get("reason"))
        return {"id": h["hold_id"], "sha": h["mission_hold_record_hash"]}

    def _decision_native(self, m, choix, ref) -> dict:
        n, h = self._natif(m), m["natif"]["hold"]
        r = n["M"].record_human_mission_decision(mission_id=n["id"], hold_id=h["id"], hold_record_hash=h["sha"], chosen_option=choix, human_decision_ref=ref, decision_store_dir=n["dec"], **n["st"])
        if r["status"] != n["M"].STATUS_DECISION_RECORDED:
            raise Refus("DECISION_NATIVE_REFUSEE", 409, r.get("reason"))
        if choix != "REFUSER":                                                # un refus laisse le HOLD ouvert : la mission native reste arrêtée
            s = n["M"].resolve_mission_hold(mission_id=n["id"], hold_id=h["id"], human_mission_decision_id=r["human_mission_decision_id"], work_unit=n["wu"], decision_store_dir=n["dec"], **n["st"])
            if s["status"] != n["M"].STATUS_HOLD_RESOLVED:
                raise Refus("HOLD_NON_LEVE", 409, s.get("reason"))
        return {"id": r["human_mission_decision_id"], "sha": r["human_mission_decision_record_hash"]}

    def _humain(self, q) -> None:
        if q.genre != "NATURAL_PERSON":
            raise Refus("DECISION_RESERVEE_A_UNE_PERSONNE", 403)

    def mi_creer(self, q, e, mission_ref, workflow):
        org = self._org(e)["corps"]["organisation"]
        d = self._pilote(q, org, mission_ref)
        if sum(x["corps"]["etat"] not in FINAUX for x in e.lister("mission")) >= e.quotas()["missions_ouvertes"]:
            raise Refus("QUOTA_DEPASSE:missions_ouvertes", 429)
        if e.trouver("mission", mission_ref):
            raise Refus("MISSION_DEJA_OUVERTE", 409)
        m = {"mission_ref": mission_ref, "etat": "OUVERTE", "initiateur": q.acteur, "workflow": self._workflow(org, d, workflow), "version_workflow": 1, "resultats": {}, "en_cours": None, "demande": None, "refuses": [], "arret": None}
        if r := [x for t in m["workflow"]["etapes"] for x in self._droits_etape(e, org, m, t)]:
            raise Refus("DROITS_INSUFFISANTS", 403, r)
        m["natif"] = self._creer_natif(m)
        return self._rendre(e.ecrire("mission", mission_ref, m, attendu=0))

    def _rendre(self, o) -> dict:
        m = o["corps"]
        return {"mission_ref": m["mission_ref"], "etat": m["etat"], "version": o["version"], "version_workflow": m["version_workflow"], "faites": sorted(m["resultats"]), "restantes": [t["id"] for t in m["workflow"]["etapes"] if t["id"] not in m["resultats"]], "demande_ref": m["demande"], "arret": m["arret"], "sha256": o["sha"]}

    def mi_lire(self, q, e, mission_ref, version=None):
        o = e.lire("mission", mission_ref, version)
        p = self._projection(o["corps"]) if version is None else None
        return {**self._rendre(o), "workflow": o["corps"]["workflow"], "resultats": o["corps"]["resultats"], "natif": {k: p.get(k) for k in ("current_state", "revision", "active_hold_id")} if p else None}

    def mi_lister(self, q, e):
        return [self._rendre(o) for o in e.lister("mission")]

    def mi_historique(self, q, e, mission_ref):
        return [{"version": x["version"], "a": x["a"], "auteur": x["auteur"], "etat": x["corps"]["etat"], "arret": x["corps"]["arret"], "sha256": x["sha"]} for x in e.versions("mission", mission_ref) or [e.lire("mission", mission_ref)]]

    # ── orchestration ──
    def mi_avancer(self, q, e, mission_ref, etapes_max=40, etapes=None):
        """`etapes` : ne lancer que celles-ci parmi les étapes prêtes (l'ordonnanceur ne lance que ce qu'il a pu réserver)."""
        org = self._org(e)["corps"]["organisation"]
        self._pilote(q, org, mission_ref)
        for _ in range(max(1, min(int(etapes_max), 40))):
            o = e.lire("mission", mission_ref)
            m = o["corps"]
            if m["etat"] not in ("OUVERTE", "EN_COURS"):
                raise Refus("MISSION_" + m["etat"], 409, m["arret"])
            if m["en_cours"]:
                raise Refus("EXECUTION_DEJA_EN_COURS", 409, {"depuis": m["en_cours"]["depuis"]})
            self._coherente(m)
            if q.bail and (x := OR.mandat(self, e, mission_ref)):              # le mandat donné à l'ordonnanceur est relu avant chaque opération
                raise Refus("MANDAT_ORDONNANCEUR:" + x[0], 403, x)
            if not q.bail:
                self._encore_admis(q, e)
            oo = self._org(e)                                                 # relu à chaque tour : un changement de mandat pendant la mission compte aussitôt
            org = oo["corps"]["organisation"]
            par_id = {t["id"]: t for t in m["workflow"]["etapes"]}
            prets = [t for t in par_id.values() if t["id"] not in m["resultats"] and all(x in m["resultats"] for x in t["depend_de"])]
            if not prets:
                m["etat"] = "TERMINEE"
                return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))
            ignorees = [t for t in prets if not _condition(t, m["resultats"])]
            if ignorees:
                for t in ignorees:
                    m["resultats"][t["id"]] = {"etat": "IGNOREE", "motif": "CONDITION_NON_REMPLIE" if t.get("si") and m["resultats"][t["si"]["de"]]["etat"] == "FAITE" else "ETAPE_AMONT_IGNOREE", "a": self._at()}
                e.ecrire("mission", mission_ref, m, attendu=o["version"])
                continue
            manques = {t["id"]: x for t in prets if (x := self._droits_etape(e, org, m, t))}
            if manques:                                                       # un droit devenu invalide arrête la mission ; rien n'est exécuté dans ce tour
                m.update(etat="BLOQUEE", arret={"motif": "DROITS_DEVENUS_INVALIDES", "etapes": manques})
                return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))
            libres = [t for t in prets if not t.get("approbation") or self._approuvee(e, m, t, oo)]
            if not libres:
                return self._demander(q, e, o, m, prets[0], oo)
            if etapes is not None and not (libres := [t for t in libres if t["id"] in etapes]):
                raise Refus("ETAPE_NON_ADMISSIBLE", 409, etapes)
            e.exiger_marge(10, 3 * (len(str(m)) + 4 * SORTIE_MAX))
            e.compter("executions_par_heure", 3600, e.quotas()["executions_par_heure"])
            m.update(etat="EN_COURS", en_cours={"etapes": [t["id"] for t in libres[:3]], "depuis": self._at(), "jeton": secrets.token_hex(8), "bail": q.bail, "travailleur": q.travailleur})
            pris = e.ecrire("mission", mission_ref, m, attendu=o["version"])      # prise exclusive : un second pilote reçoit CONFLIT_DE_VERSION
            with ThreadPoolExecutor(3) as ex:
                faits = list(ex.map(lambda t: self._executer(m, t, org), libres[:3]))
            m["en_cours"] = None
            rates = {}
            for t, f in zip(libres[:3], faits):
                if f["conforme"]:
                    m["resultats"][t["id"]] = {"etat": "FAITE", **f, "acteur": t["acteur"], "approbation": m["demande"] if t.get("approbation") else None, **({"travailleur": q.travailleur} if q.travailleur else {})}
                    if t.get("approbation"):
                        d = e.lire("demande", m["demande"])
                        e.ecrire("demande", m["demande"], {**d["corps"], "etat": "APPLIQUEE", "application": {"nature": "EXECUTION_SANS_EFFET_REEL", "sortie_sha256": f["sortie_sha256"], "a": self._at()}}, attendu=d["version"])
                        m["demande"] = None
                else:
                    rates[t["id"]] = f["raisons"]
            if rates:
                m.update(etat="BLOQUEE", arret={"motif": "ETAPE_REFUSEE", "etapes": rates})
            r = e.ecrire("mission", mission_ref, m, attendu=pris["version"])
            for t, f in zip(libres[:3], faits):
                if f["conforme"]:
                    e.ecrire("mesure", f"{t['fonction']}:{f['sortie_sha256'][:12]}:{secrets.token_hex(4)}", {"fonction": t["fonction"], "duree_s": f["duree_s"], "mission_ref": mission_ref, "etape": t["id"], "evidence_ref": "evidence:" + f["sortie_sha256"]}, attendu=0)
            if rates:
                return self._rendre(r)
        return self._rendre(e.lire("mission", mission_ref))

    def _executer(self, m, t, org) -> dict:
        debut, t0 = self._at(), time.perf_counter()
        try:
            entree = _resoudre(t["entree"], m["resultats"])
        except (Refus, KeyError, TypeError, IndexError, ValueError) as exc:                 # renvoi vers un champ absent : l'étape est refusée, la mission n'est pas laissée « en cours »
            return {"conforme": False, "raisons": ["RENVOI_INVALIDE:" + str(exc)[:120]]}
        r = WF.executer(t["fonction"], entree, {"org": org, "at": debut, "maintenant": self.horloge(), "mission_ref": m["mission_ref"], "porte": self._lire_porte, **contexte_etape(m["workflow"]["etapes"], t, m["resultats"])})
        if len(texte := canon(r["sortie"])) > SORTIE_MAX:
            return {"conforme": False, "raisons": [f"SORTIE_TROP_GRANDE:{len(texte)}"]}
        return {"conforme": r["conforme"], "raisons": r["raisons"], "sortie": r["sortie"], "sortie_sha256": sha(r["sortie"]), "entree_sha256": sha(entree), "definition_sha256": sha(t), "debut": debut, "duree_s": round(time.perf_counter() - t0, 4)}

    def _lire_porte(self) -> dict:
        from obsidia_p1_reunification_v1 import porte_noyau
        with self._verrou:
            self._porte = self._porte or porte_noyau()
        return self._porte

    # ── approbations humaines ──
    def _liaison(self, m, t, oo) -> dict:
        contenu = {"mission_ref": m["mission_ref"], "etape": t, "entree_sha256": sha(_resoudre(t["entree"], m["resultats"]))}
        return {"contenu_sha256": sha(contenu), "liaison_sha256": sha({**contenu, "version_workflow": m["version_workflow"], "organisation_sha256": oo["sha"], "mission_native": m["natif"]["mission_id"]})}

    def _demander(self, q, e, o, m, t, oo) -> dict:
        l = self._liaison(m, t, oo)
        if l["contenu_sha256"] in m["refuses"]:
            raise Refus("DEJA_REFUSEE_A_L_IDENTIQUE", 409, t["id"])
        self._perimer(e, m)                                                    # une approbation devenue non correspondante ne reste pas utilisable
        ref = "demande:" + secrets.token_hex(8)
        hold = self._tenir(m, "SECURITY_OR_PROTECTED_BOUNDARY" if t["fonction"] == "effet.demander" else "INSUFFICIENT_EVIDENCE", f"approbation humaine requise pour l'étape {t['id']}", f"Approuver l'étape {t['id']} ({t['fonction']}) ? {l['liaison_sha256']}")
        e.ecrire("demande", ref, {"nature": "PROPOSITION", "etat": "EN_ATTENTE", "mission_ref": m["mission_ref"], "etape": t["id"], "fonction": t["fonction"], "definition": t, **l, "demandeur": q.acteur, "executant": t["acteur"], "expire": iso(self.horloge() + timedelta(hours=DUREE_DEMANDE_H)), "avis": [], "decision": None, "hold": hold,
                                  "mandat": t.get("delegation"), "autorisation_souveraine": None, "application": None}, attendu=0)
        m.update(etat="EN_ATTENTE", demande=ref, arret={"motif": "APPROBATION_HUMAINE_REQUISE", "etape": t["id"]})
        m["natif"]["hold"] = hold
        return self._rendre(e.ecrire("mission", m["mission_ref"], m, attendu=o["version"]))

    def _approuvee(self, e, m, t, oo) -> bool:
        d = e.trouver("demande", m["demande"]) if m["demande"] else None
        if not d or d["corps"]["etat"] != "APPROUVEE" or d["corps"]["etape"] != t["id"]:
            return False
        c = d["corps"]
        a = c["decision"]["approbateur"]
        rev, p = self.magasin.revoques(), c["decision"].get("principal")
        inscrit = any(x["ref"] not in rev and p in (None, x["ref"]) and x["corps"]["acteur"] == a and x["corps"]["etat"] == "ACTIF" and "APPROUVER" in x["corps"]["droits"] for x in e.lister("client"))
        return c["liaison_sha256"] == self._liaison(m, t, oo)["liaison_sha256"] and I._time(c["expire"]) > self.horloge() and inscrit and a in self._actifs(oo["corps"]["organisation"])

    def ap_lister(self, q, e):
        return [{"demande_ref": o["ref"], **{k: o["corps"][k] for k in ("etat", "mission_ref", "etape", "fonction", "demandeur", "executant", "expire", "liaison_sha256")}, "expiree": I._time(o["corps"]["expire"]) <= self.horloge()} for o in e.lister("demande")]

    def ap_lire(self, q, e, demande_ref):
        o = e.lire("demande", demande_ref)
        return {"demande_ref": demande_ref, "version": o["version"], **o["corps"], "portee": "accord d'une personne pour cette étape exacte ; ce n'est ni un ticket KX108 ni un PRE ALLOW"}

    def ap_aviser(self, q, e, demande_ref, avis, motif):
        o = e.lire("demande", demande_ref)
        if avis not in ("FAVORABLE", "DEFAVORABLE", "RESERVE") or o["corps"]["etat"] != "EN_ATTENTE":
            raise Refus("AVIS_REFUSE", 409)
        o["corps"]["avis"].append({"nature": "AVIS_SANS_EFFET", "auteur": q.acteur, "genre": q.genre, "avis": avis, "motif": str(motif)[:500], "a": self._at()})
        e.ecrire("demande", demande_ref, o["corps"], attendu=o["version"])
        return {"demande_ref": demande_ref, "etat": "EN_ATTENTE", "avis": len(o["corps"]["avis"])}

    def ap_decider(self, q, e, demande_ref, liaison_sha256, choix, motif):
        self._humain(q)
        o, oo = e.lire("demande", demande_ref), self._org(e)
        c, org = o["corps"], oo["corps"]["organisation"]
        mo = e.lire("mission", c["mission_ref"])
        m = mo["corps"]
        if choix not in ("APPROUVER", "REFUSER"):
            raise Refus("CHOIX_INCONNU", 400)
        if c["etat"] != "EN_ATTENTE" or m["demande"] != demande_ref or m["etat"] != "EN_ATTENTE":
            raise Refus("DEMANDE_DEJA_TRAITEE", 409)
        if q.acteur not in self._actifs(org):
            raise Refus("APPROBATEUR_INACTIF", 403)
        if q.acteur in (c["demandeur"], c["executant"], m["initiateur"], m.get("auteurs", {}).get(c["etape"])):
            raise Refus("SEPARATION_DES_ROLES", 403)
        if I._time(c["expire"]) <= self.horloge():
            raise Refus("DEMANDE_EXPIREE", 409)
        t = next(x for x in m["workflow"]["etapes"] if x["id"] == c["etape"])
        if liaison_sha256 != c["liaison_sha256"] or self._liaison(m, t, oo)["liaison_sha256"] != c["liaison_sha256"]:
            raise Refus("DEMANDE_NON_CORRESPONDANTE", 409)
        self._coherente(m)
        d = {"nature": "DECISION_HUMAINE", "choix": choix, "approbateur": q.acteur, "principal": q.principal, "authentification": q.authentification, "motif": str(motif)[:500], "a": self._at(), "liaison_sha256": liaison_sha256}
        d["native"] = self._decision_native(m, choix, "decision:" + sha(d))
        c.update(etat="APPROUVEE" if choix == "APPROUVER" else "REFUSEE", decision=d)
        e.ecrire("demande", demande_ref, c, attendu=o["version"])
        if choix == "APPROUVER":
            m.update(etat="EN_COURS", arret=None)
            m["natif"]["hold"] = None
        else:
            m.update(etat="REFUSEE", arret={"motif": "REFUS_HUMAIN", "etape": c["etape"]}, refuses=[*m["refuses"], c["contenu_sha256"]])
        r = e.ecrire("mission", c["mission_ref"], m, attendu=mo["version"])
        return {"demande_ref": demande_ref, "etat": c["etat"], "decision_native": d["native"], "mission": self._rendre(r)}

    # ── vie de la mission ──
    def _lever(self, q, m) -> None:
        """Reprise après un arrêt : décision d'une personne responsable, enregistrée dans le magasin natif. Elle n'approuve aucune étape."""
        if m["natif"]["hold"]:
            self._humain(q)
            self._decision_native(m, "REPRENDRE_POUR_MODIFICATION", "reprise:" + q.acteur + ":" + self._at())
            m["natif"]["hold"] = None

    def _perimer(self, e, m) -> None:
        if m["demande"]:
            d = e.lire("demande", m["demande"])
            if d["corps"]["etat"] in ("EN_ATTENTE", "APPROUVEE"):
                e.ecrire("demande", m["demande"], {**d["corps"], "etat": "PERIMEE"}, attendu=d["version"])
            m["demande"] = None

    def mi_modifier(self, q, e, mission_ref, workflow):
        o, org = e.lire("mission", mission_ref), self._org(e)["corps"]["organisation"]
        m, d = o["corps"], self._pilote(q, org, mission_ref)
        if m["etat"] in FINAUX or m["en_cours"]:
            raise Refus("MISSION_NON_MODIFIABLE", 409, m["etat"])
        self._coherente(m)
        w = self._workflow(org, d, workflow)
        gardes: dict = {}
        restant = {t["id"]: t for t in w["etapes"]}
        while True:                                                           # un résultat n'est gardé que si sa définition ET tout son amont sont inchangés
            n = [i for i, t in restant.items() if i in m["resultats"] and i not in gardes and all(x in gardes for x in t["depend_de"]) and any(sha(a) == sha(t) for a in m["workflow"]["etapes"] if a["id"] == i)]
            if not n:
                break
            gardes |= {i: m["resultats"][i] for i in n}
        cand = {**m, "workflow": w}
        if r := [x for t in w["etapes"] if t["id"] not in gardes for x in self._droits_etape(e, org, cand, t)]:
            raise Refus("DROITS_INSUFFISANTS", 403, r)
        self._perimer(e, m)
        self._lever(q, m)
        abandonnes = sorted(set(m["resultats"]) - set(gardes))                 # avant la mise à jour : `m` et l'état lu sont le même objet
        anciennes = {t["id"]: sha(t) for t in m["workflow"]["etapes"]}
        m["auteurs"] = {t["id"]: a for t in w["etapes"] if (a := m.get("auteurs", {}).get(t["id"]) if anciennes.get(t["id"]) == sha(t) else q.acteur)}      # qui a écrit une étape ne l'approuve pas
        m.update(workflow=w, version_workflow=m["version_workflow"] + 1, resultats=gardes, etat="EN_COURS", arret=None)
        return {**self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"])), "resultats_abandonnes": abandonnes}

    def mi_reaffecter(self, q, e, mission_ref, etape, acteur):
        w = copy.deepcopy(e.lire("mission", mission_ref)["corps"]["workflow"])
        t = next((x for x in w["etapes"] if x["id"] == etape), None)
        if t is None:
            raise Refus("ETAPE_INCONNUE", 404)
        t["acteur"] = acteur
        t.pop("delegation", None)                                             # une délégation est nominative : elle ne suit pas la réaffectation
        return self.mi_modifier(q, e, mission_ref, w)

    def mi_suspendre(self, q, e, mission_ref, raison):
        o = e.lire("mission", mission_ref)
        m = o["corps"]
        self._pilote(q, self._org(e)["corps"]["organisation"], mission_ref)
        if m["etat"] not in ("OUVERTE", "EN_COURS", "BLOQUEE") or m["en_cours"]:
            raise Refus("MISSION_NON_SUSPENDABLE", 409, m["etat"])
        self._coherente(m)
        m["natif"]["hold"] = self._tenir(m, "INSUFFICIENT_EVIDENCE", str(raison)[:300], "Reprendre la mission ?")
        m.update(etat="SUSPENDUE", arret={"motif": "SUSPENDUE", "raison": str(raison)[:300]})
        return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))

    def mi_reprendre(self, q, e, mission_ref):
        """Reprise d'une mission suspendue, bloquée ou dont la demande a expiré. Un refus humain ne se reprend pas : il faut modifier l'étape."""
        o, org = e.lire("mission", mission_ref), self._org(e)["corps"]["organisation"]
        m = o["corps"]
        self._pilote(q, org, mission_ref)
        if m["etat"] == "REFUSEE":
            raise Refus("REFUS_HUMAIN_EN_VIGUEUR", 409, m["arret"])
        if m["etat"] == "EN_ATTENTE":
            d, t = e.lire("demande", m["demande"])["corps"], next(x for x in m["workflow"]["etapes"] if x["id"] == m["arret"]["etape"])
            if I._time(d["expire"]) > self.horloge() and self._liaison(m, t, self._org(e))["liaison_sha256"] == d["liaison_sha256"]:
                raise Refus("DECISION_HUMAINE_ATTENDUE", 409, m["demande"])
        elif m["etat"] not in ("SUSPENDUE", "BLOQUEE"):
            raise Refus("MISSION_NON_REPRENABLE", 409, m["etat"])
        self._coherente(m)
        prets = [t for t in m["workflow"]["etapes"] if t["id"] not in m["resultats"] and all(x in m["resultats"] for x in t["depend_de"])]
        if r := {t["id"]: x for t in prets if (x := self._droits_etape(e, org, m, t))}:
            raise Refus("DROITS_INSUFFISANTS", 403, r)
        self._perimer(e, m)
        self._lever(q, m)
        m.update(etat="EN_COURS", arret=None)
        return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))

    def mi_recuperer(self, q, e, mission_ref):
        """Après une interruption : l'état NATIF fait foi. Une approbation dont on n'a plus la preuve complète n'est jamais supposée : elle est redemandée."""
        o = e.lire("mission", mission_ref)
        m = o["corps"]
        self._pilote(q, self._org(e)["corps"]["organisation"], mission_ref)
        if m["etat"] in FINAUX:
            raise Refus("MISSION_" + m["etat"], 409)
        p, constat = self._projection(m), []
        if m["en_cours"]:
            j = m["en_cours"].get("bail")                                      # pris par l'ordonnanceur : son bail, prolongé tant que le travailleur vit, dit s'il est encore là
            if any(b["jeton"] == j for b in e.baux()) if j else (self.horloge() - I._time(m["en_cours"]["depuis"])).total_seconds() < BAIL_S:
                raise Refus("EXECUTION_PEUT_ETRE_ACTIVE", 409, {"bail_s": BAIL_S})
            constat.append("EXECUTION_INTERROMPUE:" + ",".join(m["en_cours"]["etapes"]))
            m["en_cours"] = None
        if p["current_state"] == "ABORTED":
            m.update(etat="ANNULEE", arret={"motif": "ANNULEE_NATIVEMENT"})
            constat.append("ANNULATION_NATIVE_REPRISE")
        elif p["current_state"] == "HELD" and (m["etat"] not in TENUS or p["active_hold_id"] != (m["natif"]["hold"] or {}).get("id")):
            from scripts.obsidia_bounded_mission_v0 import _load_hold
            h = _load_hold(p["active_hold_id"], self._natif(m)["st"]["hold_store_dir"])
            self._perimer(e, m)
            m["natif"]["hold"] = {"id": h["hold_id"], "sha": h["mission_hold_record_hash"]}
            m.update(etat="SUSPENDUE", arret={"motif": "HOLD_NATIF_RETROUVE"})
            constat.append("HOLD_NATIF_RETROUVE")
        elif p["current_state"] != "HELD" and m["etat"] in TENUS:
            self._perimer(e, m)
            m["natif"]["hold"] = None
            m.update(etat="EN_COURS", arret=None)
            constat.append("APPROBATION_NON_SUPPOSEE")
        if not constat:
            raise Refus("RIEN_A_RECUPERER", 409)
        return {**self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"])), "constat": constat}

    def mi_annuler(self, q, e, mission_ref, raison):
        o = e.lire("mission", mission_ref)
        m = o["corps"]
        self._pilote(q, self._org(e)["corps"]["organisation"], mission_ref)
        self._humain(q)
        if m["etat"] in FINAUX or m["en_cours"]:
            raise Refus("MISSION_NON_ANNULABLE", 409, m["etat"])
        n = self._natif(m)
        r = n["M"].abort_bounded_mission(mission_id=n["id"], abort_class="ABORT_WHILE_HOLD" if m["etat"] in TENUS else "ABORT_BEFORE_MUTATION", abort_reference="annulation:" + sha(str(raison))[:16], mission_store_dir=n["st"]["mission_store_dir"], work_unit=n["wu"])
        if r["status"] != n["M"].STATUS_MISSION_ABORTED:
            raise Refus("ANNULATION_NATIVE_REFUSEE", 409, r.get("reason"))
        self._perimer(e, m)
        m.update(etat="ANNULEE", arret={"motif": "ANNULEE", "raison": str(raison)[:300]})
        return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))

    def mi_cloturer(self, q, e, mission_ref):
        o = e.lire("mission", mission_ref)
        m = o["corps"]
        self._pilote(q, self._org(e)["corps"]["organisation"], mission_ref)
        if m["etat"] != "TERMINEE":
            raise Refus("MISSION_NON_TERMINEE", 409, m["etat"])
        self._coherente(m)
        m.update(etat="CLOTUREE", arret={"motif": "CLOTURE_DOCUMENTAIRE", "natif": "aucune action gouvernée exécutée : la clôture native, réservée à une action autorisée, ne s'applique pas"})
        return self._rendre(e.ecrire("mission", mission_ref, m, attendu=o["version"]))

    # ═════════ plan des étapes, sur durées mesurées (Resources, adopté dans P1 le 28/12/2026 ; propositions seulement) ═════════
    def _vue_plan(self, e, m, org) -> dict:
        ts = m["workflow"]["etapes"]
        return {"mission_extension": {"missions": [{"mission_ref": m["mission_ref"], "deadline_utc": None}], "tasks": [{"task_ref": t["id"], "mission_ref": m["mission_ref"], "resource_refs": sorted(t.get("ressources") or {})} for t in ts],
                                      "dependencies": [{"from_task_ref": t["id"], "to_task_ref": x} for t in ts for x in t["depend_de"]], "resource_observations": RH.vue(e, org, self._at())["mission_extension"]["resource_observations"]}}

    def _besoins(self, e, m) -> dict:
        mes, out = e.lister("mesure"), {}
        for t in m["workflow"]["etapes"]:
            s = R.estimer([{"duree_h": x["corps"]["duree_s"] / 3600, "evidence_ref": x["corps"]["evidence_ref"]} for x in mes if x["corps"]["fonction"] == t["fonction"]])
            d = {"duree_h": s["duree_h"], "origine": s["origine"], "mesures": s["mesures"]} if s["etat"] == "ESTIMEE" else {"duree_h": t.get("duree_supposee_h"), "origine": "SUPPOSEE", "mesures": 0}
            out[t["id"]] = {**d, "ressources": t.get("ressources") or {}}
        return out

    def pl_proposer(self, q, e, mission_ref):
        o, oo = e.lire("mission", mission_ref), self._org(e)
        m, b, at = o["corps"], None, self._at()
        b = self._besoins(e, m)
        p = R.placer(self._vue_plan(e, m, oo["corps"]["organisation"]), b, at)
        if p["etat"] != "PROPOSE":
            raise Refus("PLAN_REFUSE", 409, p["refus"])
        a = e.trouver("plan", mission_ref)
        r = e.ecrire("plan", mission_ref, {"plan": p, "besoins": b, "version_organisation": oo["version"], "version_workflow": m["version_workflow"], "origine": "PROPOSITION"}, attendu=a["version"] if a else 0)
        return {"version": r["version"], **p, "besoins": b, "adoption_canonique": R.ADOPTION["etat"]}

    def pl_reviser(self, q, e, mission_ref):
        o, oo, a = e.lire("mission", mission_ref), self._org(e), e.lire("plan", mission_ref)
        m, p = o["corps"], a["corps"]["plan"]
        if a["corps"]["version_workflow"] != m["version_workflow"]:
            raise Refus("PLAN_D_UN_AUTRE_WORKFLOW", 409)
        avant = e.lire("organisation", "organisation", a["corps"]["version_organisation"])["corps"]["organisation"]
        h = max(0.0, (self.horloge() - I._time(p["a"])).total_seconds() / 3600)
        r = R.reviser(self._vue_plan(e, m, avant), p, self._vue_plan(e, m, oo["corps"]["organisation"]), a["corps"]["besoins"], p["a"], h)
        if r["etat"] == "REVISION_PROPOSEE":
            corps = {**{k: v for k, v in p.items() if k != "plan_sha256"}, "plan": r["plan"], "duree_totale_h": r["duree_h"][1]}
            e.ecrire("plan", mission_ref, {**a["corps"], "plan": {**corps, "plan_sha256": N._sha(corps)}, "version_organisation": oo["version"], "origine": "REVISION"}, attendu=a["version"])
        return r

    def pl_comparer(self, q, e, mission_ref):
        m, p = e.lire("mission", mission_ref)["corps"], e.lire("plan", mission_ref)["corps"]["plan"]
        lignes = {i: {"prevu_s": round((b - a) * 3600, 3), "mesure_s": (m["resultats"].get(i) or {}).get("duree_s"), "etat": (m["resultats"].get(i) or {}).get("etat", "A_FAIRE")} for i, (a, b) in p["plan"].items()}
        return {"etapes": lignes, "prevu_total_s": round(p["duree_totale_h"] * 3600, 3), "travail_mesure_s": round(sum(x["mesure_s"] or 0 for x in lignes.values()), 3), "limite": "durées de ce poste, sous sa charge du moment"}

    # ═════════ preuves ═════════
    def pr_journal(self, q, e, depuis=0):
        return [x for x in e.journal() if x["seq"] > int(depuis)][:500]

    def pr_verifier(self, q, e):
        """Relit toutes les versions de tous les objets, la chaîne du journal et l'état natif des missions."""
        n = 0
        for g in ("organisation", "mission", "demande", "client", "quotas", "plan", "mesure", "ordonnancement", "porteur", "plan_global", "accueil", "progression"):
            for o in e.lister(g):
                n += len(e.versions(g, o["ref"]))
        for o in e.lister("mission"):
            self._projection(o["corps"])
        j = e.journal()
        return {"objets_verifies": n, "journal": len(j), "tete": j[-1]["sha"] if j else None, "limite": "une réécriture complète du fichier exige un témoin extérieur (F4)"}

    def op_etat(self, q, e):
        return {"organisation": q.org, "acteur": q.acteur, "droits": list(q.droits), "authentification": q.authentification, "quotas": e.quotas(), "operations": sorted(k for k, v in OPERATIONS.items() if v[1] in q.droits), "fonctions": sorted(WF.FONCTIONS)}


FINAUX = ("CLOTUREE", "ANNULEE")
TENUS = ("EN_ATTENTE", "SUSPENDUE", "REFUSEE")


def _renvois(v) -> list[dict]:
    if isinstance(v, dict):
        return [v] if "$de" in v else [y for x in v.values() for y in _renvois(x)]
    return [y for x in v for y in _renvois(x)] if isinstance(v, list) else []


def _resoudre(v, resultats: dict):
    """{"$de": étape, "champ": "a.b"} → la valeur réellement produite par cette étape."""
    if isinstance(v, dict) and "$de" in v:
        x = resultats.get(v["$de"]) or {}
        if x.get("etat") != "FAITE":
            raise Refus("RENVOI_SANS_RESULTAT", 409, v["$de"])
        x = x["sortie"]
        for k in filter(None, str(v.get("champ", "")).split(".")):
            x = x[int(k)] if isinstance(x, list) else x[k]
        return x
    if isinstance(v, dict):
        return {k: _resoudre(x, resultats) for k, x in v.items()}
    return [_resoudre(x, resultats) for x in v] if isinstance(v, list) else v


def contexte_etape(etapes: list, t: dict, resultats: dict) -> dict:
    """Ce qu'une étape peut savoir d'elle-même : son acteur, sa délégation, les résultats dont elle DÉPEND, et l'ordre du workflow."""
    return {"acteur": t.get("acteur"), "delegation": t.get("delegation"), "amont": {i: {k: resultats[i].get(k) for k in ("etat", "sortie_sha256")} for i in t.get("depend_de", []) if i in resultats}, "graphe": {x["id"]: x.get("depend_de", []) for x in etapes}}


def _condition(t: dict, resultats: dict) -> bool:
    if any(resultats[x["$de"]]["etat"] != "FAITE" for x in _renvois(t["entree"])):
        return False                                                          # l'étape lit un résultat qui n'existe pas
    if not t.get("si"):
        return True
    if resultats[t["si"]["de"]]["etat"] != "FAITE":
        return False
    return _resoudre({"$de": t["si"]["de"], "champ": t["si"].get("champ", "")}, resultats) == t["si"]["egal"]


# opération → (fonction, droit requis, champs requis, champs facultatifs). L'API et la CLI lisent CE tableau : la parité est structurelle.
OPERATIONS = {
    "etat": (Service.op_etat, "LIRE", (), ()),
    "organisation.deposer": (Service.org_deposer, "ORGANISER", ("organisation",), ()),
    "organisation.lire": (Service.org_lire, "LIRE", (), ("version",)),
    "organisation.historique": (Service.org_historique, "LIRE", (), ()),
    "organisation.evoluer": (Service.org_evoluer, "ORGANISER", ("transitions",), ("missions",)),
    "mission.creer": (Service.mi_creer, "PILOTER", ("mission_ref", "workflow"), ()),
    "mission.lire": (Service.mi_lire, "LIRE", ("mission_ref",), ("version",)),
    "mission.lister": (Service.mi_lister, "LIRE", (), ()),
    "mission.historique": (Service.mi_historique, "LIRE", ("mission_ref",), ()),
    "mission.avancer": (Service.mi_avancer, "PILOTER", ("mission_ref",), ("etapes_max", "etapes")),
    "mission.modifier": (Service.mi_modifier, "PILOTER", ("mission_ref", "workflow"), ()),
    "mission.reaffecter": (Service.mi_reaffecter, "PILOTER", ("mission_ref", "etape", "acteur"), ()),
    "mission.suspendre": (Service.mi_suspendre, "PILOTER", ("mission_ref", "raison"), ()),
    "mission.reprendre": (Service.mi_reprendre, "PILOTER", ("mission_ref",), ()),
    "mission.recuperer": (Service.mi_recuperer, "PILOTER", ("mission_ref",), ()),
    "mission.annuler": (Service.mi_annuler, "PILOTER", ("mission_ref", "raison"), ()),
    "mission.cloturer": (Service.mi_cloturer, "PILOTER", ("mission_ref",), ()),
    "approbation.lister": (Service.ap_lister, "LIRE", (), ()),
    "approbation.lire": (Service.ap_lire, "LIRE", ("demande_ref",), ()),
    "approbation.aviser": (Service.ap_aviser, "AVISER", ("demande_ref", "avis", "motif"), ()),
    "approbation.decider": (Service.ap_decider, "APPROUVER", ("demande_ref", "liaison_sha256", "choix", "motif"), ()),
    "plan.proposer": (Service.pl_proposer, "PILOTER", ("mission_ref",), ()),
    "plan.reviser": (Service.pl_reviser, "PILOTER", ("mission_ref",), ()),
    "plan.comparer": (Service.pl_comparer, "LIRE", ("mission_ref",), ()),
    "preuves.journal": (Service.pr_journal, "LIRE", (), ("depuis",)),
    "preuves.verifier": (Service.pr_verifier, "LIRE", (), ()),
}
OPERATIONS.update(OR.OPERATIONS)
OPERATIONS.update(RH.OPERATIONS)
OPERATIONS.update(EX.OPERATIONS)
