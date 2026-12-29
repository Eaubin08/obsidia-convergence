"""P1-FUNCTIONAL-01 : données FICTIVES du service (organisations, identités d'essai, workflows). Aucune personne réelle."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone

import obsidia_p1_client_service_v1 as S
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_organization_campaign_v1 as C
import obsidia_product_client_identity_v1 as I

DEBUT = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)


class Horloge:
    """Heure de laboratoire réglable ; le service réel emploie l'heure du poste."""

    def __init__(self, t: datetime = DEBUT):
        self.t = t

    def __call__(self) -> datetime:
        return self.t

    def avancer(self, **k) -> None:
        self.t += timedelta(**k)


def _remplacer(v, org):
    if isinstance(v, dict):
        return {k: _remplacer(x, org) for k, x in v.items()}
    if isinstance(v, list):
        return [_remplacer(x, org) for x in v]
    return org if v == C.ORG else v


def organisation(org: str = "org:alpha", *, missions_en_plus: int = 0, mandats: dict[str, list] | None = None, delegations: list[dict] = (), ressources: dict[str, dict] | None = None, equipe: tuple = ("actor:ada", "actor:noe")) -> dict:
    """L'organisation fictive de la campagne, reconstruite sous un autre nom par les constructeurs natifs. `missions_en_plus` : copies de la mission de relecture, pour les essais à plusieurs missions. `mandats` : {acteur: [mandat métier ou {mandat, expire}]}, une affectation native de plus par mandat. `delegations` : champs qui remplacent ceux de la délégation fictive. `ressources` : {nom: {valeur, unite}}."""
    from obsidia_product_mission_delegation_review_v1 import _FIELDS, build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import _RECORD_FIELDS, build_organization_actor_assignment_extension
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
    from periphery.company_model_v0 import company_model_snapshot_v0, company_node_v0, company_relation_v0
    src = _remplacer(copy.deepcopy(C.etablir()), org)
    champs = lambda x, ks: {k: x[k] for k in ks}  # noqa: E731
    c1 = company_model_snapshot_v0(org, [company_node_v0(**champs(n, ("organization_id", "record_id", "kind", "claim_state", "valid_at", "provenance_refs", "evidence_refs"))) for n in src["company_model_snapshot"]["nodes"]],
                                   [company_relation_v0(**champs(r, ("organization_id", "relation_id", "from_record_id", "to_record_id", "relation_kind", "claim_state", "valid_at", "provenance_refs", "evidence_refs"))) for r in src["company_model_snapshot"]["relations"]])
    ac, lc = src["actor_assignment_extension"], src["organization_lifecycle_extension"]
    corps = {k: [{c: v for c, v in x.items() if c in f} for x in ac[k]] for k, f in _RECORD_FIELDS.items() if k in ac}
    for a, ms in (mandats or {}).items():
        base = next(x for x in corps["assignments"] if x["actor_ref"] == a)
        corps["assignments"] += [{**base, "assignment_ref": f"assignment:{a.split(':')[1]}-{x['mandat'].split(':', 1)[1].replace(':', '-')}", "mandate_ref": x["mandat"], **({"expires_utc": x["expire"]} if x.get("expire") else {})} for x in ({"mandat": m} if isinstance(m, str) else m for m in ms)]
    corps["resources"] += [{**corps["resources"][0], "resource_ref": r, "resource_kind": d.get("genre", "TOOL"), "provenance_refs": ["fixture:" + r.replace(":", "-")], "evidence_refs": ["evidence:" + r.replace(":", "-")]} for r, d in (ressources or {}).items()]
    b2 = build_organization_actor_assignment_extension(company_model_snapshot=c1, **corps)
    b3 = build_organization_lifecycle_extension(company_model_snapshot=c1, actor_assignment_extension=b2, units=lc["units"], relations=lc["relations"], transitions=[])
    m = {k: src["mission_extension"][k] for k in _FIELDS}
    if missions_en_plus:
        modele = next(x for x in m["missions"] if x["mission_ref"] == "mission:audit")
        tache = next(x for x in m["tasks"] if x["task_ref"] in modele["task_refs"])
        m = {**m, "missions": [*m["missions"], *({**modele, "mission_ref": f"mission:lot-{i}", "lead_actor_ref": "actor:ada", "candidate_actor_refs": sorted(equipe), "task_refs": [f"task:lot-{i}"]} for i in range(missions_en_plus))],
             "tasks": [*m["tasks"], *({**tache, "task_ref": f"task:lot-{i}", "mission_ref": f"mission:lot-{i}", "actor_refs": ["actor:ada"]} for i in range(missions_en_plus))]}
    if delegations:
        m = {**m, "delegation_candidates": [*m["delegation_candidates"], *({**m["delegation_candidates"][0], **d} for d in delegations)]}
    if ressources:
        m = {**m, "resource_observations": [*m["resource_observations"], *({**m["resource_observations"][0], "observation_ref": "observation:" + r.replace(":", "-"), "resource_ref": r, "capacity_value": d["valeur"], "capacity_unit": d["unite"], "evidence_refs": ["evidence:" + r.replace(":", "-")]} for r, d in ressources.items())]}
    b4 = build_mission_delegation_extension(company_model_snapshot=c1, actor_assignment_extension=b2, organization_lifecycle_extension=b3, **m)
    return {**src, "company_model_snapshot": c1, "actor_assignment_extension": b2, "organization_lifecycle_extension": b3, "mission_extension": b4}


class Laboratoire:
    """Émetteur d'identités d'essai : les clés ne vivent que dans ce processus."""

    def __init__(self, service: S.Service):
        self.s, self.f = service, I.SyntheticLabIdentityProvider()
        self.revoques: list[str] = []
        self.s.faire_confiance(self.f.trust_context(), self.liste())

    def liste(self, jours: int = 400) -> dict:
        return self.f.revocation_snapshot(revoked_principal_refs=self.revoques, issued_utc=S.iso(self.s.horloge()), expires_utc=S.iso(self.s.horloge() + timedelta(days=jours)))

    def revoquer(self, principal: str) -> None:
        self.revoques.append(principal)
        self.s.actualiser_revocations(self.liste())

    def preuve(self, org: str, acteur: str, defi: str, *, genre: str = "NATURAL_PERSON", orgs=None, principal: str | None = None, **x) -> dict:
        now = self.s.horloge()
        a = {"principal_ref": principal or principal_de(org, acteur), "principal_kind": genre, "organization_refs": orgs or [org], "actor_bindings": [{"organization_ref": org, "actor_ref": acteur, "identity_ref": "identity:" + acteur.split(":")[1]}],
             "audience": S.AUDIENCE, "issued_utc": S.iso(now), "expires_utc": S.iso(now + timedelta(hours=8)), "challenge": defi, "proof_organization_ref": org, **x}
        return self.f.issue(**a)

    def session(self, org: str, acteur: str, **x) -> str:
        return self.s.ouvrir_session(self.preuve(org, acteur, self.s.defi()["defi"], **x))["session"]


def principal_de(org: str, acteur: str) -> str:
    return f"principal:{org.split(':')[1]}:{acteur.split(':')[1]}"


EQUIPE = {"actor:ada": ["LIRE", "ORGANISER", "PILOTER"], "actor:lin": ["LIRE", "APPROUVER", "AVISER"], "actor:noe": ["LIRE", "PILOTER"], "actor:mia": ["LIRE", "AVISER", "APPROUVER"], "agent:triage": ["LIRE", "AVISER", "APPROUVER", "PILOTER"]}


def etablir(s: S.Service, org: str = "org:alpha", *, deposer: bool = True, missions_en_plus: int = 0, **x) -> None:
    for a, d in EQUIPE.items():
        s.inscrire(org, principal_de(org, a), a, d)
    if deposer:
        s.appeler(s.operateur(org, "actor:ada"), "organisation.deposer", {"organisation": organisation(org, missions_en_plus=missions_en_plus, **x)})


def workflow_simple(approbation: bool = True) -> dict:
    desk = {"tool:desk": {"quantite": 1, "unite": "poste"}}
    return {"etapes": [
        {"id": "examiner", "fonction": "organisation.examiner", "ressources": desk},
        {"id": "traduire", "fonction": "besoin.traduire", "entree": {"valeur": {"besoin": "relire", "lignes": [1, 2]}}, "ressources": desk},
        {"id": "planifier", "fonction": "capacite.planifier", "entree": {"besoins": copy.deepcopy(C.BESOINS)}, "depend_de": ["examiner"], "ressources": desk, "duree_supposee_h": 0.01, "approbation": approbation},
        {"id": "signaler", "fonction": "besoin.traduire", "entree": {"valeur": {"$de": "examiner", "champ": "taches_bloquees"}}, "depend_de": ["examiner", "planifier"], "si": {"de": "examiner", "champ": "missions", "egal": 3}},
        {"id": "alerter", "fonction": "besoin.traduire", "entree": {"valeur": {"x": 1}}, "depend_de": ["examiner"], "si": {"de": "examiner", "champ": "missions", "egal": 99}}]}
