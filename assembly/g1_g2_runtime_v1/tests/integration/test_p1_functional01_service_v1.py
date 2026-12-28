"""P1-FUNCTIONAL-01 : F1 (identités, isolation, quotas, parité), F2 (approbations, reprise), F3 (orchestration, plan révisé). Données fictives."""
import copy
import json
import os
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_governance_depth_v1 as D  # noqa: E402
import obsidia_p1_organization_campaign_v1 as C  # noqa: E402
import obsidia_p1_service_lab_v1 as L  # noqa: E402

A, B = "org:alpha", "org:beta"
M = "mission:relecture"


class Banc:
    def __init__(self, d, orgs=(A,)):
        self.d, self.h = d, L.Horloge()
        self.s = S.Service(d, horloge=self.h)
        for o in orgs:
            L.etablir(self.s, o)

    def redemarrer(self):
        self.s = S.Service(self.d, horloge=self.h)

    def __call__(self, acteur, op, *, org=A, **k):
        return self.s.appeler(self.s.operateur(org, "agent:" + acteur if acteur == "triage" else "actor:" + acteur), op, k)["resultat"]

    def refus(self, code, *a, **k):
        with pytest.raises(S.Refus) as x:
            self(*a, **k)
        assert x.value.code.startswith(code), (x.value.code, x.value.detail)
        return x.value

    def attente(self, w=None):
        self("ada", "mission.creer", mission_ref=M, workflow=w or L.workflow_simple())
        r = self("ada", "mission.avancer", mission_ref=M)
        assert r["etat"] == "EN_ATTENTE"
        return r["demande_ref"], self("lin", "approbation.lire", demande_ref=r["demande_ref"])["liaison_sha256"]

    def decider(self, d, l, choix="APPROUVER", qui="lin"):
        return self(qui, "approbation.decider", demande_ref=d, liaison_sha256=l, choix=choix, motif="essai")


@pytest.fixture
def b(tmp_path):
    return Banc(tmp_path)


# ═════════ F1 : identités ═════════
def test_identite_verifiee_puis_rejeu_refuse_meme_apres_redemarrage(b):
    lab = L.Laboratoire(b.s)
    p = lab.preuve(A, "actor:ada", b.s.defi()["defi"])
    q = b.s.appelant(b.s.ouvrir_session(p)["session"])
    assert (q.org, q.acteur, q.authentification) == (A, "actor:ada", "IDENTITE_DE_LABORATOIRE")
    for _ in range(2):
        with pytest.raises(S.Refus, match="DEFI_INCONNU"):
            b.s.ouvrir_session(p)
        b.redemarrer()


@pytest.mark.parametrize("cas", ["defi-invente", "defi-perime", "signature", "autre-audience", "revoquee", "liste-perimee", "emetteur-inconnu", "acteur-non-inscrit", "organisation-inconnue", "acteur-different", "inscription-retiree"])
def test_identites_refusees(b, cas):
    lab, defi, x, attendu = L.Laboratoire(b.s), b.s.defi()["defi"], {}, "IDENTITE_REFUSEE"
    if cas == "defi-invente":
        defi, attendu = "x" * 40, "DEFI_INCONNU"
    if cas == "autre-audience":
        x = {"audience": "autre:service"}
    p = lab.preuve(A, "actor:ada", defi, **x)
    if cas == "defi-perime":
        b.h.avancer(seconds=121); attendu = "DEFI_INCONNU"
    if cas == "signature":
        p["credential"]["organization_refs"] = [A, B]
    if cas == "revoquee":
        lab.revoquer("principal:alpha:ada"); attendu = "IDENTITE_REVOQUEE"
    if cas == "liste-perimee":
        b.h.avancer(days=500); attendu = "LISTE_DE_REVOCATION_PERIMEE"
    if cas == "emetteur-inconnu":
        p["credential"]["issuer_ref"] = "lab:autre"
    if cas == "acteur-non-inscrit":
        p, attendu = lab.preuve(A, "actor:eve", defi), "ACCES_REFUSE"
    if cas == "organisation-inconnue":
        p, attendu = lab.preuve("org:fantome", "actor:ada", defi, principal="principal:alpha:ada"), "ACCES_REFUSE"
    if cas == "acteur-different":
        p, attendu = lab.preuve(A, "actor:lin", defi, principal="principal:alpha:ada"), "ACCES_REFUSE"
    if cas == "inscription-retiree":
        b.s.inscrire(A, "principal:alpha:ada", "actor:ada", [], actif=False); attendu = "ACCES_REFUSE"
    with pytest.raises(S.Refus, match=attendu):
        b.s.ouvrir_session(p)


def test_une_session_tombe_des_que_le_droit_change(b):
    lab = L.Laboratoire(b.s)
    t = {n: lab.session(A, "actor:" + n) for n in ("ada", "lin", "mia")}
    b.s.inscrire(A, "principal:alpha:ada", "actor:ada", ["LIRE"])
    with pytest.raises(S.Refus, match="SESSION_OBSOLETE"):
        b.s.appelant(t["ada"])
    lab.revoquer("principal:alpha:lin")
    with pytest.raises(S.Refus, match="IDENTITE_REVOQUEE"):
        b.s.appelant(t["lin"])
    with pytest.raises(S.Refus, match="LISTE_DE_REVOCATION_EN_RECUL"):
        lab.revoques.clear() or b.s.actualiser_revocations(lab.liste())
    b.h.avancer(minutes=16)
    with pytest.raises(S.Refus, match="SESSION_EXPIRED"):
        b.s.appelant(t["mia"])
    b.redemarrer()
    with pytest.raises(S.Refus, match="SESSION_ABSENTE"):
        b.s.appelant(t["mia"])


# ═════════ F1 : isolation ═════════
def test_deux_organisations_ne_se_voient_jamais(tmp_path):
    b = Banc(tmp_path, (A, B))
    d, l = b.attente()
    vide = {op: b("ada", op, org=B) for op in ("mission.lister", "approbation.lister")}
    assert vide == {"mission.lister": [], "approbation.lister": []}
    autre = b.refus("OBJET_INCONNU", "ada", "mission.lire", org=B, mission_ref=M)
    absent = b.refus("OBJET_INCONNU", "ada", "mission.lire", org=B, mission_ref="mission:nulle-part")
    assert (autre.http, sorted(autre.detail)) == (absent.http, sorted(absent.detail))          # aucune fuite d'existence
    b.refus("OBJET_INCONNU", "lin", "approbation.decider", org=B, demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    b.refus("OBJET_INCONNU", "lin", "approbation.lire", org=B, demande_ref=d)
    for op, k in (("mission.avancer", {}), ("mission.annuler", {"raison": "x"}), ("mission.suspendre", {"raison": "x"})):
        b.refus("OBJET_INCONNU", "ada", op, org=B, mission_ref=M, **k)
    b.refus("ENTREE_INVALIDE", "ada", "mission.lire", org=B, mission_ref=M, organization_ref=A)
    assert A not in json.dumps([b("ada", "preuves.journal", org=B), b("ada", "organisation.lire", org=B)])
    assert b("ada", "preuves.verifier", org=B)["objets_verifies"] and b("lin", "approbation.lire", demande_ref=d)["etat"] == "EN_ATTENTE"


def test_une_organisation_ne_depose_pas_les_donnees_d_une_autre(tmp_path):
    s = S.Service(tmp_path, horloge=L.Horloge())
    L.etablir(s, B, deposer=False)
    with pytest.raises(S.Refus, match="ORGANISATION_D_UN_AUTRE_ESPACE"):
        s.appeler(s.operateur(B, "actor:ada"), "organisation.deposer", {"organisation": L.organisation(A)})
    faux = L.organisation(B)
    faux["actor_assignment_extension"]["actors"][0]["actor_kind"] = "AI_AGENT"                 # contenu modifié sous une empreinte ancienne
    with pytest.raises(S.Refus):
        s.appeler(s.operateur(B, "actor:ada"), "organisation.deposer", {"organisation": faux})


def test_une_meme_identite_dans_deux_organisations_ne_delegue_rien(tmp_path):
    b = Banc(tmp_path, (A,))
    L.etablir(b.s, B)
    lab = L.Laboratoire(b.s)
    p = lab.preuve(A, "actor:ada", b.s.defi()["defi"], orgs=[A, B])
    q = b.s.appelant(b.s.ouvrir_session(p)["session"])
    assert q.org == A
    with pytest.raises(S.Refus, match="OBJET_INCONNU"):
        b.s.appeler(q, "mission.lire", {"mission_ref": M})
    p = lab.preuve(B, "actor:ada", b.s.defi()["defi"], orgs=[A, B], principal="principal:alpha:ada")       # inscrite dans A, pas dans B
    with pytest.raises(S.Refus, match="ACCES_REFUSE"):
        b.s.ouvrir_session(p)


# ═════════ F1 : quotas ═════════
def test_le_quota_est_partage_et_survit_au_redemarrage(tmp_path):
    b = Banc(tmp_path, (A, B))
    b.s.fixer_quotas(A, requetes_par_minute=12)
    b.h.avancer(minutes=1)

    def un(i):
        try:
            b(("ada", "lin", "mia")[i % 3], "etat" if i % 2 else "operation.inconnue")            # un refus consomme aussi
            return "OK"
        except S.Refus as x:
            return x.code
    with ThreadPoolExecutor(6) as ex:
        r = list(ex.map(un, range(30)))
    assert sum(x == "QUOTA_DEPASSE:requetes_par_minute" for x in r) == 18
    b.redemarrer()
    b.refus("QUOTA_DEPASSE:requetes_par_minute", "ada", "etat")
    assert b("ada", "etat", org=B)                                                              # l'autre organisation n'en souffre pas
    b.h.avancer(minutes=1)
    assert b("ada", "etat")["quotas"]["requetes_par_minute"] == 12


def test_quotas_de_stockage_missions_sessions_executions(b):
    lab = L.Laboratoire(b.s)
    b.s.fixer_quotas(A, sessions=1, missions_ouvertes=0)
    lab.session(A, "actor:ada")
    with pytest.raises(S.Refus, match="QUOTA_DEPASSE:sessions"):
        lab.session(A, "actor:lin")
    b.refus("QUOTA_DEPASSE:missions_ouvertes", "ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    b.s.fixer_quotas(A, missions_ouvertes=5, executions_par_heure=0)
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    b.refus("QUOTA_DEPASSE:executions_par_heure", "ada", "mission.avancer", mission_ref=M)
    b.s.fixer_quotas(A, executions_par_heure=100, objets=9)
    b.refus("QUOTA_DEPASSE:objets", "ada", "mission.avancer", mission_ref=M)
    b.s.fixer_quotas(A, objets=5000)
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "EN_ATTENTE"                    # le dépassement n'a laissé aucune étape prise
    b.refus("ENTREE_INVALIDE", "ada", "etat", quotas={"objets": 10**9})                          # un client ne règle pas ses quotas


# ═════════ F2 : approbations ═════════
def test_mission_arretee_puis_reprise_apres_redemarrage(b):
    d, l = b.attente()
    for _ in range(2):
        b.redemarrer()
        b.refus("MISSION_EN_ATTENTE", "ada", "mission.avancer", mission_ref=M)
        assert [x["demande_ref"] for x in b("lin", "approbation.lister")] == [d]
    r = b.decider(d, l)
    assert r["decision_native"]["id"].startswith("hmd-")
    b.redemarrer()
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"
    x = b("lin", "approbation.lire", demande_ref=d)
    assert x["etat"] == "APPLIQUEE" and x["autorisation_souveraine"] is None and x["decision"]["nature"] == "DECISION_HUMAINE" and x["application"]["nature"] == "EXECUTION_SANS_EFFET_REEL"
    assert not {"approval_status", "execution_authority_hash", "pre_allow"} & set(json.dumps(x).split('"'))
    b.refus("DEMANDE_DEJA_TRAITEE", "mia", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    assert b("ada", "mission.cloturer", mission_ref=M)["etat"] == "CLOTUREE"
    b.refus("MISSION_NON_MODIFIABLE", "ada", "mission.modifier", mission_ref=M, workflow=L.workflow_simple())


def test_un_refus_empeche_la_suite_et_ne_se_contourne_pas(b):
    d, l = b.attente()
    assert b.decider(d, l, "REFUSER")["etat"] == "REFUSEE"
    b.redemarrer()
    b.refus("MISSION_REFUSEE", "ada", "mission.avancer", mission_ref=M)
    b.refus("REFUS_HUMAIN_EN_VIGUEUR", "ada", "mission.reprendre", mission_ref=M)
    b.refus("DEMANDE_DEJA_TRAITEE", "mia", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    b("ada", "mission.modifier", mission_ref=M, workflow=L.workflow_simple())                    # même étape, nouvelle version
    b.refus("DEJA_REFUSEE_A_L_IDENTIQUE", "ada", "mission.avancer", mission_ref=M)
    w = L.workflow_simple()
    w["etapes"][2]["entree"]["besoins"]["task:relire"]["duree_h"] = 4
    r = b("ada", "mission.modifier", mission_ref=M, workflow=w)
    assert r["faites"] == ["alerter", "examiner", "traduire"]                                    # le travail inchangé est conservé
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "EN_ATTENTE" and r["demande_ref"] != d


@pytest.mark.parametrize("qui,code", [("ada", "DROIT_ABSENT"), ("noe", "DROIT_ABSENT"), ("triage", "DECISION_RESERVEE_A_UNE_PERSONNE")])
def test_qui_ne_peut_pas_approuver(b, qui, code):
    d, l = b.attente()
    b.refus(code, qui, "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")


def test_demandeur_non_correspondance_expiration_et_avis(b):
    d, l = b.attente()
    b.s.inscrire(A, "principal:alpha:ada", "actor:ada", list(S.DROITS))
    b.refus("SEPARATION_DES_ROLES", "ada", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    b.refus("DEMANDE_NON_CORRESPONDANTE", "lin", "approbation.decider", demande_ref=d, liaison_sha256="0" * 64, choix="APPROUVER", motif="x")
    b("triage", "approbation.aviser", demande_ref=d, avis="FAVORABLE", motif="calcul relu")
    b.refus("MISSION_EN_ATTENTE", "ada", "mission.avancer", mission_ref=M)                       # un avis favorable ne fait rien avancer
    b.refus("DECISION_HUMAINE_ATTENDUE", "ada", "mission.reprendre", mission_ref=M)
    b.h.avancer(hours=25)
    b.refus("DEMANDE_EXPIREE", "lin", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="x")
    b("ada", "mission.reprendre", mission_ref=M)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "EN_ATTENTE" and r["demande_ref"] != d and b("lin", "approbation.lire", demande_ref=d)["etat"] == "PERIMEE"


@pytest.mark.parametrize("cas", ["temps", "approbateur-retire", "organisation-changee"])
def test_une_approbation_devenue_invalide_ne_sert_pas(b, cas):
    d, l = b.attente()
    b.decider(d, l)
    if cas == "temps":
        b.h.avancer(hours=25)
    elif cas == "approbateur-retire":
        b.s.inscrire(A, "principal:alpha:lin", "actor:lin", ["LIRE"])
    else:
        b.h.avancer(days=1)
        b.s.fixer_quotas(A)                                                                     # sans rapport : ne doit rien changer
        m = C.missions("T0")
        b("ada", "organisation.evoluer", transitions=[], missions={"tasks": m["tasks"], "resource_observations": [{**x, "capacity_value": 3} for x in m["resource_observations"]]})
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "EN_ATTENTE" and r["demande_ref"] != d and "planifier" in r["restantes"]
    assert b("mia", "approbation.lire", demande_ref=d)["etat"] == "PERIMEE"


def test_un_effet_reel_reste_a_la_porte_meme_approuve(b):
    w = {"etapes": [{"id": "agir", "fonction": "effet.demander", "entree": {"operation": "WORLD_ACTION"}, "approbation": True}]}
    sans = copy.deepcopy(w)
    sans["etapes"][0].pop("approbation")
    b.refus("EFFET_SANS_APPROBATION", "ada", "mission.creer", mission_ref=M, workflow=sans)
    b.decider(*b.attente(w))
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "BLOQUEE" and r["arret"]["etapes"]["agir"][0].startswith("PORTE_KX108:HOLD") and r["faites"] == []


# ═════════ C03/C04 : droits, vie de la mission, interruptions ═════════
def test_changement_de_mandat_pendant_la_mission(b):
    """Le remplacement de l'actrice responsable (transition native) arrête la mission ; la nouvelle personne responsable la réaffecte."""
    w = L.workflow_simple(False)
    w["etapes"][2]["depend_de"] = ["examiner", "traduire"]
    b("ada", "mission.creer", mission_ref=M, workflow=w)
    b("ada", "mission.avancer", mission_ref=M, etapes_max=1)
    b.h.t = L.datetime(2027, 1, 10, 10, tzinfo=L.timezone.utc)
    m = C.missions("T1")
    r = b("ada", "organisation.evoluer", transitions=L._remplacer(C.TRANSITIONS["T0"](), A), missions=L._remplacer(m, A))
    assert {x["etape"] for x in r["missions_a_revoir"]} == {"planifier", "signaler", "alerter"}
    b.refus("PILOTE_NON_RESPONSABLE", "ada", "mission.avancer", mission_ref=M)
    b.s.inscrire(A, "principal:alpha:lin", "actor:lin", list(S.DROITS))
    r = b("lin", "mission.avancer", mission_ref=M)
    assert r["etat"] == "BLOQUEE" and "ACTEUR_INACTIF:actor:ada" in r["arret"]["etapes"]["planifier"]
    b.refus("DROITS_INSUFFISANTS", "lin", "mission.reprendre", mission_ref=M)
    w = b("lin", "mission.lire", mission_ref=M)["workflow"]
    for x in w["etapes"]:
        if x["id"] in ("planifier", "signaler", "alerter"):
            x["acteur"] = "actor:lin"
    assert b("lin", "mission.modifier", mission_ref=M, workflow=w)["faites"] == ["examiner", "traduire"]
    b.redemarrer()
    assert b("lin", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"
    assert [x["version"] for x in b("lin", "organisation.historique")] == [1, 2]


def test_evolutions_refusees(b):
    etrangere = C.TRANSITIONS["T0"]()                                                           # affectation d'une AUTRE organisation
    t = L._remplacer(C.TRANSITIONS["T0"](), A)
    b.refus("TRANSITION_PAS_ENCORE_EN_VIGUEUR", "ada", "organisation.evoluer", transitions=t)
    b.h.t = L.datetime(2027, 1, 10, 10, tzinfo=L.timezone.utc)
    assert any("MISSION_SANS_RESPONSABLE_ACTIF" in x for x in b.refus("EVOLUTION_REFUSEE", "ada", "organisation.evoluer", transitions=t).detail)
    assert "CROSS_ORGANIZATION" in b.refus("DECLARATION_INVALIDE", "ada", "organisation.evoluer", transitions=etrangere, missions=L._remplacer(C.missions("T1"), A)).detail
    b.refus("DROIT_ABSENT", "lin", "organisation.evoluer", transitions=t)
    assert b("ada", "organisation.lire")["version"] == 1


def test_delegation_expiree_retire_le_droit(b):
    w = {"etapes": [{"id": "un", "fonction": "organisation.examiner", "acteur": "actor:lin", "delegation": "delegation:relecture"}]}
    b("ada", "mission.creer", mission_ref=M, workflow=w)
    fin = next(x for x in b("ada", "organisation.lire")["organisation"]["mission_extension"]["delegation_candidates"])["expires_utc"]
    b.h.t = S.I._time(fin)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert any("DELEGATION_HORS_DELAI" in x or "RESPONSABLE_INACTIF" in x for x in r["arret"]["etapes"]["un"]) if r["etat"] == "BLOQUEE" else False
    b.refus("DROITS_INSUFFISANTS", "ada", "mission.reprendre", mission_ref=M)


def test_suspendre_reprendre_annuler(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
    b("ada", "mission.suspendre", mission_ref=M, raison="pause")
    b.redemarrer()
    b.refus("MISSION_SUSPENDUE", "ada", "mission.avancer", mission_ref=M)
    assert b("ada", "mission.lire", mission_ref=M)["natif"]["current_state"] == "HELD"
    b("ada", "mission.reprendre", mission_ref=M)
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "EN_ATTENTE"
    assert b("ada", "mission.annuler", mission_ref=M, raison="abandon")["etat"] == "ANNULEE"
    assert b("ada", "mission.lire", mission_ref=M)["natif"]["current_state"] == "ABORTED"
    b.refus("MISSION_ANNULEE", "ada", "mission.avancer", mission_ref=M)
    assert [x["etat"] for x in b("ada", "mission.historique", mission_ref=M)][-1] == "ANNULEE"


def _couper(monkeypatch, b, genre, apres):
    """Interruption simulée : le processus « meurt » à l'écriture désignée."""
    vrai = S.Espace.ecrire

    def ecrire(self, g, ref, corps, *, attendu):
        if g == genre and apres(corps):
            raise KeyboardInterrupt
        return vrai(self, g, ref, corps, attendu=attendu)
    monkeypatch.setattr(S.Espace, "ecrire", ecrire)


@pytest.mark.parametrize("coupure", ["pendant-execution", "apres-hold-natif", "apres-decision-native"])
def test_interruption_puis_recuperation_sans_supposer_l_accord(b, monkeypatch, coupure):
    if coupure == "apres-decision-native":
        d, l = b.attente()
        _couper(monkeypatch, b, "demande", lambda c: c["etat"] == "APPROUVEE")
        with pytest.raises(KeyboardInterrupt):
            b.decider(d, l)
    else:
        b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple())
        _couper(monkeypatch, b, "mission" if coupure == "pendant-execution" else "demande", lambda c: coupure != "pendant-execution" or (c["resultats"] and c["en_cours"] is None))
        with pytest.raises(KeyboardInterrupt):
            b("ada", "mission.avancer", mission_ref=M)
    monkeypatch.undo()
    b.redemarrer()
    if coupure == "pendant-execution":
        b.refus("EXECUTION_DEJA_EN_COURS", "ada", "mission.avancer", mission_ref=M)
        b.refus("EXECUTION_PEUT_ETRE_ACTIVE", "ada", "mission.recuperer", mission_ref=M)
        b.h.avancer(minutes=16)
    elif coupure == "apres-hold-natif":
        b.refus("ETAT_A_RECUPERER", "ada", "mission.avancer", mission_ref=M)
    r = b("ada", "mission.recuperer", mission_ref=M)
    assert r["constat"][0].split(":")[0] == {"pendant-execution": "EXECUTION_INTERROMPUE", "apres-hold-natif": "HOLD_NATIF_RETROUVE", "apres-decision-native": "APPROBATION_NON_SUPPOSEE"}[coupure]
    if r["etat"] == "SUSPENDUE":
        b("ada", "mission.reprendre", mission_ref=M)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "EN_ATTENTE" and "planifier" in r["restantes"]                           # l'accord est redemandé, jamais supposé
    b.decider(r["demande_ref"], b("lin", "approbation.lire", demande_ref=r["demande_ref"])["liaison_sha256"])
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"


# ═════════ F3 : orchestration ═════════
def test_l_ordre_les_conditions_et_les_renvois_sont_executes(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple(False))
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"
    r = b("ada", "mission.lire", mission_ref=M)["resultats"]
    assert r["alerter"]["etat"] == "IGNOREE" and r["signaler"]["etat"] == "FAITE" and r["planifier"]["sortie"]["etat"] == "PROPOSE"
    from obsidia_p1_workflow_functions_v1 import traduire
    assert r["signaler"]["sortie"] == traduire({"valeur": r["examiner"]["sortie"]["taches_bloquees"]}, {})["sortie"]      # la donnée vient bien de l'étape amont
    assert all(x["duree_s"] > 0 for x in r.values() if x["etat"] == "FAITE")


@pytest.mark.parametrize("change,code", [
    (lambda w: w[0].update(fonction="os.system"), "FONCTION_NON_AUTORISEE"), (lambda w: w[0].update(depend_de=["signaler"]), "WORKFLOW_CYCLIQUE"), (lambda w: w[0].update(depend_de=["x"]), "DEPENDANCE_INCONNUE"),
    (lambda w: w[3].update(depend_de=["planifier"]), "RENVOI_SANS_DEPENDANCE"), (lambda w: w.append(dict(w[0])), "WORKFLOW_INVALIDE"), (lambda w: w[0].update(allow=True), "WORKFLOW_INVALIDE"),
    (lambda w: w[0].update(acteur="actor:noe"), "DROITS_INSUFFISANTS"), (lambda w: w[0].update(ressources={"tool:desk": {"quantite": 9, "unite": "poste"}}), "DROITS_INSUFFISANTS"), (lambda w: w[0].update(delegation="delegation:inventee"), "DROITS_INSUFFISANTS")])
def test_workflows_refuses(b, change, code):
    w = L.workflow_simple()
    change(w["etapes"])
    b.refus(code, "ada", "mission.creer", mission_ref=M, workflow=w)


def test_une_etape_en_echec_arrete_la_suite(b):
    w = L.workflow_simple(False)
    w["etapes"][2]["entree"]["besoins"]["task:reparer"]["ressources"]["tool:desk"]["quantite"] = 9
    b("ada", "mission.creer", mission_ref=M, workflow=w)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "BLOQUEE" and "signaler" in r["restantes"] and "BESOIN_SUPERIEUR" in json.dumps(r["arret"])
    r = b("ada", "mission.modifier", mission_ref=M, workflow=L.workflow_simple(False))
    assert "planifier" not in r["faites"] and b("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"


def test_un_renvoi_casse_ne_laisse_pas_la_mission_prise(b):
    w = L.workflow_simple(False)
    w["etapes"][3]["entree"]["valeur"]["champ"] = "absent"
    b("ada", "mission.creer", mission_ref=M, workflow=w)
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "BLOQUEE" and r["arret"]["etapes"]["signaler"][0].startswith("RENVOI_INVALIDE")


def test_deux_pilotes_simultanes_n_executent_pas_deux_fois(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple(False))

    def un(_):
        try:
            return b("ada", "mission.avancer", mission_ref=M)["etat"]
        except S.Refus as x:
            return x.code
    with ThreadPoolExecutor(4) as ex:
        r = list(ex.map(un, range(4)))
    assert set(r) <= {"TERMINEE", "CONFLIT_DE_VERSION", "EXECUTION_DEJA_EN_COURS", "MISSION_TERMINEE"} and "TERMINEE" in r
    assert len(b.s.espace(A, "x").lister("mesure")) == 4                                         # quatre étapes, quatre exécutions


def test_plan_sur_durees_mesurees_puis_revise_quand_une_ressource_change(b):
    def tour():
        b("ada", "mission.creer", mission_ref=M, workflow=w)
        b("ada", "mission.avancer", mission_ref=M)
    w = {"etapes": [{"id": f"e{i}", "fonction": "besoin.traduire", "entree": {"valeur": {"n": i}}, "duree_supposee_h": 2, "ressources": {"tool:desk": {"quantite": 1, "unite": "poste"}}} for i in range(4)]}
    b("ada", "mission.creer", mission_ref=M, workflow=w)
    p = b("ada", "plan.proposer", mission_ref=M)
    assert p["duree_totale_h"] == 4 and p["reservation_creee"] is False and p["adoption_canonique"] == "ADOPTEE_DANS_P1"      # deux postes, quatre fois 2 h
    b.h.avancer(hours=1)
    assert b("ada", "plan.reviser", mission_ref=M)["etat"] == "INCHANGE"
    m = C.missions("T0")
    moins = [{**x, "valid_to_utc": S.iso(b.h())} if x["resource_ref"] == "tool:desk" else x for x in m["resource_observations"]]
    desk = next(x for x in m["resource_observations"] if x["resource_ref"] == "tool:desk")
    moins += [{**desk, "observation_ref": "observation:desk-b", "capacity_value": 2, "valid_from_utc": S.iso(b.h()), "valid_to_utc": "2026-12-15T12:00:00Z"}, {**desk, "observation_ref": "observation:desk-c", "capacity_value": 1, "valid_from_utc": "2026-12-15T12:00:00Z"}]
    b("ada", "organisation.evoluer", transitions=[], missions={"tasks": m["tasks"], "resource_observations": moins})
    r = b("ada", "plan.reviser", mission_ref=M)
    assert r["etat"] == "REVISION_PROPOSEE" and r["duree_h"] == [4, 6] and len(r["conservees"]) == 2
    assert b("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"
    p = b("ada", "plan.proposer", mission_ref=M)
    assert {x["origine"] for x in p["besoins"].values()} == {"MESUREE"} and 0 < p["duree_totale_h"] < 0.1     # les durées réelles remplacent les suppositions
    c = b("ada", "plan.comparer", mission_ref=M)
    assert all(x["mesure_s"] > 0 for x in c["etapes"].values())


def test_une_ressource_perdue_bloque_l_etape(b):
    b("ada", "mission.creer", mission_ref=M, workflow=L.workflow_simple(False))
    m = C.missions("T0")
    b("ada", "organisation.evoluer", transitions=[], missions={"tasks": m["tasks"], "resource_observations": [{**x, "status": "UNAVAILABLE_DECLARED"} if x["resource_ref"] == "tool:desk" else x for x in m["resource_observations"]]})
    r = b("ada", "mission.avancer", mission_ref=M)
    assert r["etat"] == "BLOQUEE" and "RESSOURCE_INDISPONIBLE:tool:desk" in r["arret"]["etapes"]["examiner"] and r["faites"] == []


# ═════════ preuves ═════════
@pytest.mark.parametrize("cible", ["objet", "journal", "trou", "natif"])
def test_une_alteration_du_stockage_est_detectee(b, cible):
    b.attente()
    con = sqlite3.connect(b.d / "service.db")
    with pytest.raises(sqlite3.IntegrityError, match="HISTORIQUE_IMMUABLE"):
        con.execute("DELETE FROM p1c_journal")
    con.rollback()
    for t in ("p1c_objets", "p1c_journal"):
        for g in ("UPDATE", "DELETE"):
            con.execute(f"DROP TRIGGER {t}_{g}")                                                # quelqu'un qui tient le fichier peut retirer la garde ; la chaîne reste
    if cible == "objet":
        con.execute("UPDATE p1c_objets SET corps=replace(corps,'EN_ATTENTE','APPROUVEE') WHERE genre='demande'")
    elif cible == "journal":
        con.execute("UPDATE p1c_journal SET corps=replace(corps,'mission.creer','mission.lire')")
    elif cible == "trou":
        con.execute("DELETE FROM p1c_journal WHERE seq=2")
    else:
        f = next((b.d / "natif").rglob("holds/*.json"))
        f.write_text(f.read_text(encoding="utf-8").replace("INSUFFICIENT_EVIDENCE", "ARCHIVE_OR_DELETE"), encoding="utf-8")
    con.commit()
    con.close()
    if cible == "natif":
        d = b("lin", "approbation.lister")[0]
        b.refus("", "lin", "approbation.decider", demande_ref=d["demande_ref"], liaison_sha256=d["liaison_sha256"], choix="APPROUVER", motif="x")
    else:
        b.refus({"objet": "OBJET_ALTERE"}.get(cible, "JOURNAL_ALTERE"), "ada", "preuves.verifier")


# ═════════ API ═════════
@pytest.fixture
def api(tmp_path):
    from fastapi.testclient import TestClient

    from p1_governance_console.backend.api import create_app
    b = Banc(tmp_path / "s", (A, B))
    b.lab = L.Laboratoire(b.s)
    b.web = TestClient(create_app(tmp_path / "console.db", client_service=b.s, clients_only=True))
    b.ouverte = TestClient(create_app(tmp_path / "console.db", client_service=b.s))
    return b


def _entrer(b, org, acteur):
    d = b.web.post("/api/p1/client/defi").json()["defi"]
    r = b.web.post("/api/p1/client/session", json=b.lab.preuve(org, acteur, d))
    assert r.status_code == 200, r.text
    h = {"X-Obsidia-Session": r.json()["session"]}
    return lambda op, **k: b.web.post("/api/p1/client/op/" + op, json=k, headers=h)


def test_api_authentifiee_isolee_et_parite_avec_la_cli(api):
    ada, lin, autre = _entrer(api, A, "actor:ada"), _entrer(api, A, "actor:lin"), _entrer(api, B, "actor:ada")
    assert ada("mission.creer", mission_ref=M, workflow=L.workflow_simple()).status_code == 200
    r = ada("mission.avancer", mission_ref=M).json()["resultat"]
    assert autre("mission.lire", mission_ref=M).status_code == 404 and autre("mission.lister").json()["resultat"] == []
    x = lin("approbation.lire", demande_ref=r["demande_ref"]).json()["resultat"]
    assert lin("approbation.decider", demande_ref=r["demande_ref"], liaison_sha256=x["liaison_sha256"], choix="APPROUVER", motif="api").status_code == 200
    assert api("ada", "mission.avancer", mission_ref=M)["etat"] == "TERMINEE"                    # commencée par l'API, finie par la CLI
    for op, (_, droit, requis, _p) in S.OPERATIONS.items():                                      # même issue, réussite ou refus, par les deux entrées
        k = {c: {"mission_ref": M, "demande_ref": r["demande_ref"]}.get(c, "x") for c in requis}
        if op in ("mission.cloturer", "mission.annuler", "plan.proposer"):                       # changent l'état : comparées juste après, sur deux organisations jumelles
            continue
        web = ada(op, **k).json()
        try:
            loc = api.s.appeler(api.s.operateur(A, "actor:ada"), op, k)["resultat"]
            assert web["statut"] == "OK", (op, web)
            if op not in ("etat", "preuves.journal", "preuves.verifier"):
                net = lambda x: {y: v for y, v in x.items() if y not in ("mandat_version", "expire")} if isinstance(x, dict) and op.startswith("ordonnanceur.") else x  # noqa: E731 — confier deux fois rend deux versions du mandat
                assert net(json.loads(json.dumps(loc))) == net(web["resultat"]), op
        except S.Refus as exc:
            assert web["raison"] == exc.code, op
    api("ada", "mission.creer", org=B, mission_ref=M, workflow=L.workflow_simple(False))
    api("ada", "mission.avancer", org=B, mission_ref=M)
    net = lambda x: {k: v for k, v in x.items() if k in ("etat", "faites", "restantes", "arret", "adoption_canonique", "autorisee", "allocation_effectuee")}  # noqa: E731
    for op, k in (("plan.proposer", {}), ("mission.cloturer", {})):
        assert net(ada(op, mission_ref=M, **k).json()["resultat"]) == net(api("ada", op, org=B, mission_ref=M, **k)), op
    assert ada("mission.annuler", mission_ref=M, raison="x").json()["raison"] == api.refus("MISSION_NON_ANNULABLE", "ada", "mission.annuler", org=B, mission_ref=M, raison="x").code


def test_api_contournements(api):
    w = api.web
    assert w.post("/api/p1/client/op/etat", json={}).status_code == 401
    assert w.post("/api/p1/client/op/etat", json={}, headers={"X-Obsidia-Session": "lab-session:" + "0" * 32, "X-Obsidia-Environment": "FOUNDER"}).status_code == 401
    ada = _entrer(api, A, "actor:ada")
    assert ada("client.inscrire").status_code == 404 and ada("quotas.fixer").status_code == 404   # l'exploitation n'est pas exposée
    assert ada("mission.lire", mission_ref=M, organisation_ref=B).status_code == 400
    assert w.post("/api/p1/client/op/etat", content=b"{" + b" " * 4_000_001).status_code == 413
    assert w.post("/api/p1/client/op/etat", content=iter([b"{}"])).status_code == 413
    app_routes = [r for r in w.app.app.routes if getattr(r, "methods", None)] if hasattr(w.app, "app") and hasattr(w.app.app, "routes") else [r for r in w.app.routes if getattr(r, "methods", None)]
    hors = [r.path for r in app_routes if not r.path.startswith("/api/p1/client/")]
    assert len(hors) > 200
    for p in hors:                                                                               # aucune route historique ne répond en mode client
        x = w.request("GET", p.replace("{", "").replace("}", ""))
        assert x.status_code == 404 and x.json()["raison"] == "ROUTE_FERMEE_EN_MODE_CLIENT", p
    for p in ("//api/health", "/api/p1/client/../../v16/approvals", "/api/p1/client", "/API/p1/client/defi"):
        assert w.get(p).status_code in (404, 405), p


def test_la_console_locale_n_expose_pas_les_donnees_des_clients(api):
    marque = api("ada", "organisation.lire")["sha256"]
    for p in ("/api/export", "/api/portable/export", "/api/v16/backup/export", "/api/v16/approvals", "/api/missions"):
        r = api.ouverte.get(p)
        assert marque not in r.text and "actor:noe" not in r.text and "p1c_" not in r.text, p


def test_serveur_reel_redemarre_et_garde_les_demandes(tmp_path):
    """Deux processus serveur successifs, sur un vrai port ; heure réelle du poste."""
    import socket
    import urllib.error
    import urllib.request

    from p1_governance_console.config.console_config import default_config
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    s = S.Service(tmp_path / "p1_client", magasin=tmp_path / "console.db")
    L.etablir(s)
    lab = L.Laboratoire(s)
    (tmp_path / "config.json").write_text(json.dumps({**default_config(), "paths": {**default_config()["paths"], "database_path": str(tmp_path / "console.db")}}), encoding="utf-8")
    env = {**{k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, "OBSIDIA_P1_CONFIG": str(tmp_path / "config.json")}
    lanceur = [sys.executable, "-B", str(ROOT / "apps/p1_governance_console/backend/server.py"), "--port", str(port)]

    def web(op, corps=None, t=""):
        q = urllib.request.Request(f"http://127.0.0.1:{port}/api/p1/client/{op}", json.dumps(corps or {}).encode(), {"Content-Type": "application/json", "X-Obsidia-Session": t})
        with urllib.request.urlopen(q) as r:
            return json.loads(r.read())

    def demarrer(*options):
        p = subprocess.Popen([*lanceur, *options], cwd=tmp_path, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(240):
            try:
                web("defi")
                return p
            except OSError:
                time.sleep(0.25)
        p.kill()
        raise AssertionError("serveur non démarré")

    def entrer(a):
        return web("session", lab.preuve(A, a, web("defi")["defi"]))["session"]
    p = demarrer("--clients-seulement")
    try:
        with pytest.raises(urllib.error.HTTPError) as x:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health")
        assert x.value.code == 404
        t = entrer("actor:ada")
        web("op/mission.creer", {"mission_ref": M, "workflow": L.workflow_simple()}, t)
        d = web("op/mission.avancer", {"mission_ref": M}, t)["resultat"]["demande_ref"]
        p.kill(); p.wait()                                                                       # arrêt brutal
        p = demarrer("--clients-seulement")
        with pytest.raises(urllib.error.HTTPError) as x:
            web("op/etat", {}, t)
        assert x.value.code == 401
        t, u = entrer("actor:ada"), entrer("actor:lin")
        e = web("op/approbation.lister", {}, u)["resultat"]
        assert [y["demande_ref"] for y in e] == [d]
        web("op/approbation.decider", {"demande_ref": d, "liaison_sha256": e[0]["liaison_sha256"], "choix": "APPROUVER", "motif": "serveur"}, u)
        assert web("op/mission.avancer", {"mission_ref": M}, t)["resultat"]["etat"] == "TERMINEE"
        p.kill(); p.wait()
        p = demarrer()                                                                           # console locale habituelle : démarre toujours
        assert urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health").status == 200
    finally:
        p.kill(); p.wait()


def test_hors_du_poste_la_console_non_authentifiee_est_refusee():
    r = subprocess.run([sys.executable, "-B", str(ROOT / "apps/p1_governance_console/backend/server.py"), "--host", "0.0.0.0"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 2 and "--clients-seulement" in r.stderr


# ═════════ CLI ═════════
def test_cli_service(tmp_path, capsys):
    import obsidia_p1_functions_cli_v1 as F
    run = lambda *a: F.main(["--base", str(tmp_path / "b"), "service", *a])  # noqa: E731
    d = tmp_path / "m"
    assert run("modele", "--dossier", str(d)) == 0 and run("modele", "--dossier", str(d)) == 2
    for a, r in L.EQUIPE.items():
        assert run("inscrire", A, L.principal_de(A, a), a, "--droits", ",".join(r)) == 0
    ap = lambda op, qui, *x: run("appeler", op, "--organisation", A, "--acteur", qui, *x)  # noqa: E731
    assert ap("organisation.deposer", "actor:ada", "--entree", str(d / "organisation.json")) == 0
    assert ap("mission.creer", "actor:ada", "--entree", str(d / "workflow.json")) == 0
    assert ap("mission.avancer", "actor:ada", "--champ", "mission_ref=" + M) == 0
    capsys.readouterr()
    assert ap("approbation.lister", "actor:lin") == 0 and "EN_ATTENTE" in capsys.readouterr().out
    assert ap("mission.avancer", "actor:lin", "--champ", "mission_ref=" + M) == 2 and "DROIT_ABSENT" in capsys.readouterr().out
    assert ap("etat", "actor:inconnu") == 2 and run("quotas", A, "--valeur", "objets=100") == 0 and run("quotas", A, "--valeur", "zz=1") == 2 and run("operations") == 0
