"""P1-FUNCTIONAL-02 : ordonnanceur (cycle de vie, dépendances, concurrence, mandats, reprises) et porteurs de ressources. Données fictives."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests" / "integration")):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_governance_depth_v1 as D  # noqa: E402
import obsidia_p1_organization_campaign_v1 as C  # noqa: E402
import obsidia_p1_resource_holders_v1 as RH  # noqa: E402
import obsidia_p1_scheduler_v1 as O  # noqa: E402
import obsidia_p1_service_lab_v1 as L  # noqa: E402

A, B = "org:alpha", "org:beta"
LOT = "mission:lot-{}".format
DESK = lambda n=1: {"tool:desk": {"quantite": n, "unite": "poste"}}  # noqa: E731


def chaine(n=2, ressources=None, **x):
    return {"etapes": [{"id": f"e{i}", "fonction": "besoin.traduire", "entree": {"valeur": {"n": i}}, "depend_de": [f"e{i - 1}"] if i else [], **({"ressources": ressources} if ressources else {}), **x} for i in range(n)]}


class Coupure(BaseException):
    """Aucun `except Exception` ne la rattrape : comme un processus tué."""


class Banc:
    def __init__(self, d, orgs=(A,), n=6, horloge=True):
        self.d, self.h = d, L.Horloge() if horloge else None
        self.s = S.Service(d, horloge=self.h)
        for o in orgs:
            L.etablir(self.s, o, missions_en_plus=n)
            self.s.fixer_quotas(o, requetes_par_minute=100_000, missions_ouvertes=100, executions_par_heure=100_000)
        self.t = O.Travailleur(self.s, "travailleur:essai")

    def __call__(self, acteur, op, *, org=A, **k):
        return self.s.appeler(self.s.operateur(org, "agent:triage" if acteur == "triage" else "actor:" + acteur), op, k)["resultat"]

    def refus(self, code, *a, **k):
        with pytest.raises(S.Refus) as x:
            self(*a, **k)
        assert x.value.code.startswith(code), (x.value.code, x.value.detail)
        return x.value

    def mission(self, i=0, w=None, org=A, **k):
        self("ada", "mission.creer", org=org, mission_ref=LOT(i), workflow=w or chaine())
        self("ada", "ordonnanceur.confier", org=org, mission_ref=LOT(i), **k)
        return LOT(i)

    def vue(self, ref, org=A):
        return next(x for x in self("ada", "ordonnanceur.etat", org=org)["missions"] if x["mission_ref"] == ref)

    def vider(self, t=None, limite=200):
        faits = []
        while (r := (t or self.t).tour()) and len(faits) < limite:
            faits.append(r)
        return faits


@pytest.fixture
def b(tmp_path):
    return Banc(tmp_path)


# ═════════ cycle de vie ═════════
def test_une_mission_non_confiee_n_est_jamais_touchee(b):
    b("ada", "mission.creer", mission_ref=LOT(0), workflow=chaine())
    assert b.vue(LOT(0))["situation"] == "RECUE" and b.t.tour() is None
    b("ada", "ordonnanceur.confier", mission_ref=LOT(0))
    assert b.vue(LOT(0))["situation"] == "PRETE"
    b.vider()
    assert b.vue(LOT(0))["situation"] == "TERMINEE" and b.t.tour() is None
    r = b("ada", "ordonnanceur.recu", mission_ref=LOT(0))
    assert r["prises"] == 2 and all(e["travailleur"] == "travailleur:essai" for e in r["etapes"].values()) and r["execution_authorized"] is False


def test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne(b):
    w = chaine(2)
    w["etapes"][1]["approbation"] = True
    m = b.mission(0, w)
    b.vider()
    v = b.vue(m)
    assert v["situation"] == "ATTENTE_APPROBATION" and b.t.tour() is None
    d = v["motif"]["demande_ref"]
    q = b.t._appelant(b.s.espace(A, "x"), b.s.espace(A, "x").lire("ordonnancement", m))
    l = b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"]
    for op, k, code in (("approbation.decider", {"demande_ref": d, "liaison_sha256": l, "choix": "APPROUVER", "motif": "x"}, "DROIT_ABSENT"), ("ordonnanceur.confier", {"mission_ref": m}, "DECISION_RESERVEE"), ("mission.annuler", {"mission_ref": m, "raison": "x"}, "DECISION_RESERVEE")):
        with pytest.raises(S.Refus, match=code):
            b.s.appeler(q, op, k)
    b("lin", "approbation.decider", demande_ref=d, liaison_sha256=l, choix="APPROUVER", motif="vu")
    b.vider()
    assert b.vue(m)["situation"] == "TERMINEE" and b("ada", "ordonnanceur.recu", mission_ref=m)["etapes"]["e1"]["approbation"] == d


def test_un_refus_humain_arrete_la_mission_et_son_aval_mais_pas_les_autres(b):
    w = chaine(1)
    w["etapes"][0]["approbation"] = True
    b.mission(0, w), b.mission(1, apres=[{"mission_ref": LOT(0)}]), b.mission(2)
    b.vider()
    d = b.vue(LOT(0))["motif"]["demande_ref"]
    b("lin", "approbation.decider", demande_ref=d, liaison_sha256=b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], choix="REFUSER", motif="non")
    b.vider()
    assert [b.vue(LOT(i))["situation"] for i in range(3)] == ["REFUSEE", "ATTENTE_DEPENDANCE", "TERMINEE"]
    assert b.vue(LOT(1))["motif"][0]["etat"] == "DEPENDANCE_REFUSEE"


def test_une_approbation_qui_ne_correspond_plus_n_est_pas_utilisee(b):
    w = chaine(2)
    w["etapes"][1]["approbation"] = True
    m = b.mission(0, w)
    b.vider()
    d = b.vue(m)["motif"]["demande_ref"]
    b("lin", "approbation.decider", demande_ref=d, liaison_sha256=b("lin", "approbation.lire", demande_ref=d)["liaison_sha256"], choix="APPROUVER", motif="vu")
    w["etapes"][1]["entree"] = {"valeur": {"n": "autre"}}
    b("ada", "mission.modifier", mission_ref=m, workflow=w)
    b.vider()
    v = b.vue(m)
    assert v["situation"] == "ATTENTE_APPROBATION" and v["motif"]["demande_ref"] != d and v["faites"] == 1


def test_etape_en_echec_erreur_sans_relance_automatique(b):
    m = b.mission(0, {"etapes": [{"id": "x", "fonction": "besoin.traduire", "entree": {"valeur": "def f(:", "format": "PYTHON_SOURCE"}}]})
    b.vider()
    assert b.vue(m)["situation"] == "EN_ERREUR" and b.t.tour() is None
    b("ada", "mission.modifier", mission_ref=m, workflow=chaine(1))
    b.vider()
    assert b.vue(m)["situation"] == "TERMINEE"


def test_suspension_et_reprise_par_une_personne(b):
    m = b.mission(0, chaine(3))
    b.t.tour()
    b("ada", "mission.suspendre", mission_ref=m, raison="attendre")
    assert b.t.tour() is None and b.vue(m)["situation"] == "SUSPENDUE"
    b("ada", "mission.reprendre", mission_ref=m)
    b.vider()
    assert b.vue(m)["situation"] == "TERMINEE"


# ═════════ dépendances ═════════
def test_dependances_multiples_transitives_et_recomposition(b):
    for i, ap in enumerate(([], [0], [0], [1, 2], [3])):
        b.mission(i, apres=[{"mission_ref": LOT(j)} for j in ap])
    faits = [f.split()[1] for f in b.vider() if f.endswith("TERMINEE")]
    assert faits[0] == LOT(0) and set(faits[1:3]) == {LOT(1), LOT(2)} and faits[3:] == [LOT(3), LOT(4)]
    i = b("ada", "ordonnanceur.impact", mission_ref=LOT(1))
    assert i["aval"] == [LOT(3), LOT(4)] and i["immediats"] == [LOT(3)] and i["sans_autre_route"] == []
    assert b("ada", "ordonnanceur.impact", mission_ref=LOT(3))["sans_autre_route"] == [LOT(4)]


def test_cycle_refuse_y_compris_a_travers_plusieurs_missions(b):
    b.mission(0), b.mission(1, apres=[{"mission_ref": LOT(0)}]), b.mission(2, apres=[{"mission_ref": LOT(1)}])
    b.refus("DEPENDANCES_CYCLIQUES", "ada", "ordonnanceur.confier", mission_ref=LOT(0), apres=[{"mission_ref": LOT(2)}])
    b.refus("DEPENDANCES_CYCLIQUES", "ada", "ordonnanceur.confier", mission_ref=LOT(0), apres=[{"mission_ref": LOT(0)}])
    b.refus("DEPENDANCE_INVALIDE", "ada", "ordonnanceur.confier", mission_ref=LOT(0), apres=[{"mission_ref": "mission:absente"}])
    assert len(b.vider()) == 9


def test_condition_de_sortie_annulation_et_invalidation(b):
    b.mission(0, chaine(1)), b.mission(1, chaine(1))
    r = b("ada", "mission.avancer", mission_ref=LOT(0))
    termes = b("ada", "mission.lire", mission_ref=LOT(0))["resultats"]["e0"]["sortie"]["termes"]
    assert r["faites"] == ["e0"]
    b.mission(2, apres=[{"mission_ref": LOT(0), "etape": "e0", "champ": "termes", "egal": termes}])
    b.mission(3, apres=[{"mission_ref": LOT(0), "etape": "e0", "champ": "termes", "egal": -1}])
    b.mission(4, apres=[{"mission_ref": LOT(1)}])
    b("ada", "mission.annuler", mission_ref=LOT(1), raison="abandon")
    b.vider()
    assert b.vue(LOT(2))["situation"] == "TERMINEE" and b.vue(LOT(3))["motif"][0]["etat"] == "CONDITION_NON_REMPLIE" and b.vue(LOT(4))["motif"][0]["etat"] == "DEPENDANCE_ANNULEE"
    b("ada", "ordonnanceur.confier", mission_ref=LOT(4), apres=[])                              # recomposition décidée par la personne responsable
    b.vider()
    assert b.vue(LOT(4))["situation"] == "TERMINEE"


def test_amont_rouvert_invalide_l_aval(b):
    b.mission(0, chaine(1)), b.mission(1, chaine(3), apres=[{"mission_ref": LOT(0)}])
    while b.vue(LOT(1))["faites"] == 0:
        b.t.tour()
    b("ada", "mission.modifier", mission_ref=LOT(0), workflow={"etapes": [{"id": "neuf", "fonction": "besoin.traduire", "entree": {"valeur": 7}, "approbation": True}]})
    b.vider()
    assert b.vue(LOT(0))["situation"] == "ATTENTE_APPROBATION" and b.vue(LOT(1))["situation"] == "ATTENTE_DEPENDANCE" and b.vue(LOT(1))["faites"] == 1


# ═════════ mandat relu à chaque opération ═════════
def _modifier_mission(b, **v):
    o = b("ada", "organisation.lire")["organisation"]["mission_extension"]
    b("ada", "organisation.evoluer", transitions=[], missions={"missions": [{**x, **v} if x["mission_ref"] == LOT(0) else x for x in o["missions"]]})


@pytest.mark.parametrize("cas", ["expire", "revoque", "responsable", "rattachement", "droit-retire", "pilote-absent"])
def test_mandat_qui_ne_tient_plus(b, cas):
    m = b.mission(0, chaine(3))
    b.t.tour()
    attendu = {"expire": "MANDAT_EXPIRE", "revoque": "MANDAT_REVOQUE", "responsable": "RESPONSABLE_MODIFIE", "rattachement": "CADRE_MODIFIE", "droit-retire": "DROIT_DU_RESPONSABLE_RETIRE", "pilote-absent": "DROIT_DU_RESPONSABLE_RETIRE"}[cas]
    if cas == "expire":
        b.h.avancer(hours=25)
    if cas == "revoque":
        b("ada", "ordonnanceur.retirer", mission_ref=m)
    if cas == "responsable":
        _modifier_mission(b, lead_actor_ref="actor:noe")
    if cas == "rattachement":
        _modifier_mission(b, unit_ref="unit:it")                                               # la mission passe sous une autre unité : autre juridiction d'organisation
    if cas in ("droit-retire", "pilote-absent"):
        b.s.inscrire(A, L.principal_de(A, "actor:ada"), "actor:ada", ["LIRE"], actif=cas == "droit-retire")
    assert b.t.tour() is None
    e = b.s.espace(A, "x")
    assert len(e.lire("mission", m)["corps"]["resultats"]) == 1 and attendu in O.mandat(b.s, e, m)


def test_mandat_retire_entre_le_choix_et_l_execution(b, monkeypatch):
    """Le mandat tombe APRÈS que le travailleur a choisi et pris la mission : l'opération elle-même le relit."""
    m = b.mission(0, chaine(2))
    vrai = S.Espace.prendre

    def prendre(e, *a, **k):
        j = vrai(e, *a, **k)
        b("ada", "ordonnanceur.retirer", mission_ref=m)
        return j
    monkeypatch.setattr(S.Espace, "prendre", prendre)
    assert b.t.tour() is None and b.s.espace(A, "x").lire("mission", m)["corps"]["resultats"] == {} and b.s.espace(A, "x").baux() == []


def test_quota_epuise_attend_puis_reprend_sans_toucher_l_autre_organisation(tmp_path):
    b = Banc(tmp_path, (A, B))
    b.mission(0, chaine(3)), b.mission(0, chaine(3), org=B)
    b.s.fixer_quotas(A, executions_par_heure=1)
    b.vider()
    assert b.vue(LOT(0))["faites"] == 1 and b.vue(LOT(0), B)["situation"] == "TERMINEE" and b.t.incidents[-1]["code"] == "QUOTA_DEPASSE:executions_par_heure"
    b.h.avancer(hours=1)
    b.vider()
    b.h.avancer(hours=1)
    b.vider()
    assert b.vue(LOT(0))["situation"] in ("TERMINEE", "PRETE") and b.vue(LOT(0))["faites"] == 3


# ═════════ ressources ═════════
def _capacite_desk(b, v):
    o = b("ada", "organisation.lire")["organisation"]["mission_extension"]
    b("ada", "organisation.evoluer", transitions=[], missions={"resource_observations": [{**x, "capacity_value": v, "status": "SHARED_DECLARED"} if v and x["resource_ref"] == "tool:desk" else {**x, "status": "UNAVAILABLE_DECLARED"} if x["resource_ref"] == "tool:desk" else x for x in o["resource_observations"]]})


def test_ressource_retiree_puis_revenue(b):
    m = b.mission(0, chaine(3, DESK()))
    b.t.tour()
    _capacite_desk(b, 0)
    b.vider()
    assert b.vue(m)["situation"] == "ATTENTE_RESSOURCE" and b.vue(m)["faites"] == 1 and b.t.tour() is None
    _capacite_desk(b, 2)
    assert b.vider()[0].endswith("RESSOURCE_RETROUVEE") and b.vue(m)["situation"] == "TERMINEE"


def test_reservations_atomiques_jamais_au_dela_de_la_capacite(b):
    e = b.s.espace(A, "x")
    j = e.prendre(LOT(0), "t1", 60, {"tool:desk": (1, 2)})
    e.prendre(LOT(1), "t2", 60, {"tool:desk": (1, 2)})
    with pytest.raises(S.Refus, match="RESSOURCE_OCCUPEE"):
        e.prendre(LOT(2), "t3", 60, {"software:triage": (1, 1), "tool:desk": (1, 2)})
    assert not [x for x in e.baux() if x["travailleur"] == "t3"]                               # tout ou rien
    with pytest.raises(S.Refus, match="MISSION_DEJA_PRISE"):
        e.prendre(LOT(0), "t3", 60)
    e.liberer(j)
    e.prendre(LOT(2), "t3", 60, {"tool:desk": (1, 2)})
    b.h.avancer(seconds=61)
    assert e.baux() == [] and not e.prolonger(j, 60)
    assert b.s.espace(B, "x").baux() == []


def test_etapes_paralleles_bornees_par_la_capacite(b):
    w = {"etapes": [{"id": f"p{i}", "fonction": "besoin.traduire", "entree": {"valeur": i}, "ressources": DESK()} for i in range(3)]}
    m = b.mission(0, w)
    b.t.tour()
    assert b.vue(m)["faites"] == 2                                                             # deux postes : deux étapes, pas trois


def test_porteurs_dynamiques_sept_lectures_distinctes(b):
    k = "machine:atelier-7"
    r = {"processeurs": {"valeur": 1, "unite": "processeur"}, "accelerateur": {"valeur": 4, "unite": "carte"}}
    b("ada", "ressource.declarer", porteur_ref=k, genre="MACHINE_LOCALE", ressources=r)
    w = chaine(2, {k + ":processeurs": {"quantite": 1, "unite": "processeur"}})
    b.refus("DROITS_INSUFFISANTS", "ada", "mission.creer", mission_ref=LOT(0), workflow=w)      # déclarée n'est pas utilisable
    b.refus("DROIT_ABSENT", "ada", "ressource.reconnaitre", porteur_ref=k)
    b.refus("DECISION_RESERVEE", "triage", "ressource.reconnaitre", porteur_ref=k)
    b("lin", "ressource.reconnaitre", porteur_ref=k)
    b.refus("DROITS_INSUFFISANTS", "ada", "mission.creer", mission_ref=LOT(0), workflow=chaine(1, {k + ":accelerateur": {"quantite": 5, "unite": "carte"}}))
    b("ada", "ressource.observer", porteur_ref=k)
    l = b("ada", "ressource.etat")["ressources"]
    assert l[k + ":processeurs"]["verifiee"] and l[k + ":processeurs"]["observee"] >= 1 and not l[k + ":accelerateur"]["verifiee"] and l[k + ":accelerateur"]["observee"] is None
    assert not any(x["allouee"] or x["autorisee"] for x in l.values())
    m = b.mission(0, w)
    b.t.tour()
    b("ada", "ressource.retirer", porteur_ref=k, motif="panne")
    b.vider()
    assert b.vue(m)["situation"] == "ATTENTE_RESSOURCE" and b.vue(m)["faites"] == 1


def test_machine_distante_jamais_observee_d_ici_et_remplacement(b):
    r = {"processeurs": {"valeur": 8, "unite": "processeur"}}
    for x in ("machine:nord", "machine:sud"):
        b("ada", "ressource.declarer", porteur_ref=x, genre="MACHINE_DISTANTE", ressources=r)
    b.refus("OBSERVATION_IMPOSSIBLE", "ada", "ressource.observer", porteur_ref="machine:nord")
    b.refus("REMPLACEMENT_REFUSE", "ada", "ressource.remplacer", porteur_ref="machine:nord", nouveau_ref="machine:sud")
    b("lin", "ressource.reconnaitre", porteur_ref="machine:nord"), b("lin", "ressource.reconnaitre", porteur_ref="machine:sud")
    b.mission(0, chaine(1, {"machine:nord:processeurs": {"quantite": 8, "unite": "processeur"}}))
    x = b("ada", "ressource.remplacer", porteur_ref="machine:nord", nouveau_ref="machine:sud")
    assert x["etapes_a_modifier"] == [{"mission_ref": LOT(0), "etape": "e0"}] and x["ressources_non_reprises"] == []
    b.vider()
    assert b.vue(LOT(0))["situation"] == "ATTENTE_RESSOURCE"


def test_mesure_perimee_redevient_inconnue(b):
    k = "machine:locale"
    b("ada", "ressource.declarer", porteur_ref=k, genre="MACHINE_LOCALE", ressources={"processeurs": {"valeur": 1, "unite": "processeur"}})
    b("lin", "ressource.reconnaitre", porteur_ref=k), b("ada", "ressource.observer", porteur_ref=k)
    assert b("ada", "ressource.etat")["ressources"][k + ":processeurs"]["disponible"] == 1
    b.h.avancer(seconds=RH.FRAICHEUR_S + 1)
    assert b("ada", "ressource.etat")["ressources"][k + ":processeurs"]["disponible"] == 0


def test_plan_global_priorites_degradation_revision_continuite(b):
    lent = dict(duree_supposee_h=2)
    b.mission(0, chaine(1, DESK(2), **lent), priorite=2), b.mission(2, chaine(1, DESK(2), **lent), priorite=0), b.mission(1, chaine(1, DESK(2), **lent), priorite=9, apres=[{"mission_ref": LOT(2)}])
    p = b("ada", "ressource.planifier")
    assert {k: v[0] for k, v in p["plan"].items()} == {LOT(2) + "/e0": 0, LOT(1) + "/e0": 2, LOT(0) + "/e0": 4} and p["allouee"] is False       # l'amont d'une mission prioritaire passe avec elle
    c = b("ada", "ressource.continuite")["pertes"]["tool:desk"]
    assert c["continuent"] == [] and len(c["missions_touchees"]) == 3
    assert b("ada", "ressource.reviser")["etat"] == "INCHANGE" and b("ada", "ressource.planifier")["etat"] == "PROPOSE"
    b.mission(3, chaine(1, {"software:triage": {"quantite": 1, "unite": "licence"}}))                                                         # durée inconnue : plan entier impossible, plan dégradé dit lequel est écarté
    d = b("ada", "ressource.planifier")
    assert d["etat"] == "PROPOSE_DEGRADE" and d["missions_ecartees"] == [LOT(3)] and any("BESOIN_NON_ESTIME" in x for x in d["motifs"])
    _capacite_desk(b, 1)
    r = b("ada", "ressource.reviser")
    assert r["etat"] == "REFUSE" and any(x.startswith("BESOIN_SUPERIEUR") for x in r["refus"])      # chaque étape demande deux postes, il n'en reste qu'un : rien n'est inventé


# ═════════ interruptions ═════════
def _couper(b, monkeypatch, ou):
    """Le travailleur disparaît à un point précis ; comme pour un arrêt brutal, son bail n'est pas rendu."""
    with monkeypatch.context() as m:
        m.setattr(S.Espace, "liberer", lambda *a: None)

        def stop(*a, **k):
            raise Coupure
        if ou == "apres-reservation":
            m.setattr(S.Service, "mi_avancer", stop), m.setitem(S.OPERATIONS, "mission.avancer", (stop, *S.OPERATIONS["mission.avancer"][1:]))
        elif ou == "pendant-l-etape":
            m.setattr(S.Service, "_executer", stop)
        else:
            vrai, vus = S.Espace.ecrire, []

            def ecrire(e, genre, ref, corps, **k):
                if genre == "mission" and not corps["en_cours"] and vus and ou == "avant-ecriture-du-resultat":
                    raise Coupure
                if genre == "mesure" and ou == "resultat-ecrit-avant-la-preuve":
                    raise Coupure
                vus.append(genre)
                return vrai(e, genre, ref, corps, **k)
            m.setattr(S.Espace, "ecrire", ecrire)
        with pytest.raises(Coupure):
            b.t.tour()


@pytest.mark.parametrize("ou,faites,situation", [("apres-reservation", 0, "PRETE"), ("pendant-l-etape", 0, "INTERROMPUE"), ("avant-ecriture-du-resultat", 0, "INTERROMPUE"), ("resultat-ecrit-avant-la-preuve", 1, "PRETE")])
def test_travailleur_perdu(b, monkeypatch, ou, faites, situation):
    m = b.mission(0, chaine(3, DESK(2)))
    _couper(b, monkeypatch, ou)
    b.s = S.Service(b.d, horloge=b.h)                                                          # redémarrage
    autre = O.Travailleur(b.s, "travailleur:second")
    assert autre.tour() is None, "le bail du disparu protège encore la mission et sa ressource"
    b.h.avancer(seconds=61)
    assert (b.vue(m)["faites"], b.vue(m)["situation"]) == (faites, situation)
    faits = b.vider(autre)
    r = b("ada", "ordonnanceur.recu", mission_ref=m)
    assert r["etat"] == "TERMINEE" and len(r["etapes"]) == 3 and ("RECUPEREE" in faits[0]) == (situation == "INTERROMPUE")
    assert b("ada", "preuves.verifier")["objets_verifies"]


def test_travailleur_ressuscite_ne_peut_plus_ecrire(b, monkeypatch):
    """Un travailleur gelé plus longtemps que son bail se réveille après la reprise : son résultat est refusé, un seul est retenu."""
    m, vrai, second = b.mission(0, chaine(1)), S.Service._executer, []

    def lent(s, *a):
        r = vrai(s, *a)
        if not second:
            second.append(1)
            b.h.avancer(seconds=61)
            second.append(b.vider(O.Travailleur(b.s, "travailleur:second")))
        return r
    monkeypatch.setattr(S.Service, "_executer", lent)
    assert b.t.tour() is None                                                                  # CONFLIT_DE_VERSION : rien d'écrit
    r = b("ada", "ordonnanceur.recu", mission_ref=m)
    assert r["etat"] == "TERMINEE" and r["etapes"]["e0"]["travailleur"] == "travailleur:second"


def test_trop_d_interruptions_quarantaine_puis_reconciliation_humaine(b, monkeypatch):
    m = b.mission(0, chaine(1))
    for i in range(O.INTERRUPTIONS_MAX):
        _couper(b, monkeypatch, "pendant-l-etape")
        b.h.avancer(seconds=61)
        r = b.t.tour()
    assert r.endswith("QUARANTAINE") and b.vue(m)["situation"] == "QUARANTAINE" and b.t.tour() is None
    b.refus("QUARANTAINE_A_RECONCILIER", "ada", "ordonnanceur.confier", mission_ref=m)
    e = b.s.espace(A, "x")
    with pytest.raises(S.Refus, match="DECISION_RESERVEE"):
        b.s.appeler(b.t._appelant(e, e.lire("ordonnancement", m)), "ordonnanceur.reconcilier", {"mission_ref": m, "motif": "x"})
    b("ada", "ordonnanceur.reconcilier", mission_ref=m, motif="cause trouvée")
    b.vider()
    assert b.vue(m)["situation"] == "TERMINEE"


def test_etat_natif_altere_mis_en_quarantaine_sans_arreter_les_autres(b):
    m = b.mission(0, chaine(2))
    b.mission(1)
    n = b.s.espace(A, "x").lire("mission", m)["corps"]["natif"]["dossier"]
    f = next((b.d / "natif" / n / "missions").rglob("*.json"))
    f.write_text(f.read_text(encoding="utf-8").replace("depot-labo", "depot-faux"), encoding="utf-8")
    b.vider()
    assert b.vue(m)["situation"] == "QUARANTAINE" and b.vue(LOT(1))["situation"] == "TERMINEE"
    b.refus("MISSION_NATIVE_ALTEREE", "ada", "ordonnanceur.reconcilier", mission_ref=m, motif="ignorer")


# ═════════ concurrence réelle ═════════
def test_quatre_travailleurs_une_seule_prise_par_etape(b, monkeypatch):
    n, vues, verrou, vrai, actifs, pic = 6, [], threading.Lock(), S.Service._executer, [0], [0]

    def exe(s, m, t, org):
        with verrou:
            vues.append((m["mission_ref"], t["id"])); actifs[0] += 1; pic[0] = max(pic[0], actifs[0])
        time.sleep(0.03)
        r = vrai(s, m, t, org)
        with verrou:
            actifs[0] -= 1
        return r
    monkeypatch.setattr(S.Service, "_executer", exe)
    for i in range(n):
        b.mission(i, chaine(3, DESK()))
    ts = [O.Travailleur(S.Service(b.d, horloge=b.h), f"travailleur:{i}") for i in range(4)]

    def vivre(t):
        vide = 0
        while vide < 15:
            vide = 0 if t.tour() else vide + 1
            time.sleep(0.01 if vide else 0)
    fs = [threading.Thread(target=vivre, args=(t,)) for t in ts]
    [f.start() for f in fs], [f.join() for f in fs]
    b.vider()
    assert all(b.vue(LOT(i))["situation"] == "TERMINEE" for i in range(n))
    assert len(vues) == len(set(vues)) == 3 * n and pic[0] <= 2 and sum(t.faits > 0 for t in ts) >= 2
    assert not [i for t in ts for i in t.incidents]


_LENT = """
import sys, time, pathlib
sys.path[:0] = [{r!r}, {s!r}]
import obsidia_p1_workflow_functions_v1 as WF
import obsidia_p1_client_service_v1 as S, obsidia_p1_scheduler_v1 as O
vrai = WF.FONCTIONS["besoin.traduire"]
def lent(e, c):
    pathlib.Path({m!r}).write_text("ici"); time.sleep(120); return vrai(e, c)
WF.FONCTIONS["besoin.traduire"] = lent
O.Travailleur(S.Service({d!r}), "travailleur:tue", bail_s=3).tour()
"""


def test_processus_tue_puis_repris_par_un_processus_de_fond(tmp_path):
    """Heure et processus réels : un travailleur est tué en pleine étape ; un travailleur détaché, démarré ensuite, reprend et s'arrête sur demande."""
    b = Banc(tmp_path / "s", n=2, horloge=False)
    m, marque = b.mission(0, chaine(2)), tmp_path / "marque"
    p = subprocess.Popen([sys.executable, "-c", _LENT.format(r=str(ROOT), s=str(ROOT / "scripts"), m=str(marque), d=str(b.d))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while not marque.exists() and time.time() - t0 < 60:
        time.sleep(0.1)
    assert b.vue(m)["situation"] == "EN_COURS"
    p.kill(), p.wait()
    w = O.demarrer(b.d, nombre=1, duree_max_s=120, bail_s=3)[0]
    try:
        t0 = time.time()
        while b.vue(m)["situation"] != "TERMINEE" and time.time() - t0 < 60:
            time.sleep(0.3)
        r = b("ada", "ordonnanceur.recu", mission_ref=m)
        assert r["etat"] == "TERMINEE" and {x["travailleur"] for x in r["etapes"].values()} == {w["id"]} and r["mandats"][-1]["interruptions"] == 1
        time.sleep(3)
        assert b.s.magasin.demander_arret(w["id"]) == 1
        assert w["processus"].wait(20) == 0
    finally:
        w["processus"].poll() is None and w["processus"].kill()
    j = json.loads((b.d / "ordonnanceur" / (w["id"].split(":")[1] + ".log")).read_text(encoding="utf-8").splitlines()[-1])
    assert j["motif"] == "ARRET_DEMANDE" and j["tours"] <= j["faits"] + 5                       # au repos il attend, il ne relit pas les missions en boucle
    assert next(x for x in b("ada", "ordonnanceur.etat")["travailleurs"] if x["id"] == w["id"])["etat"] == "ARRETE"


def test_strategies_et_equite_entre_organisations(tmp_path):
    b = Banc(tmp_path, (A, B))
    for i in range(3):
        b.mission(i, chaine(2), priorite=i)
    b.mission(0, chaine(2), org=B, priorite=0)
    t = O.Travailleur(b.s, strategie="PRIORITE")
    assert t.tour().split()[1] == LOT(2)
    q = O.Travailleur(b.s, strategie="EQUITABLE")
    assert {q.tour().split()[0] for _ in range(2)} == {A, B}
    with pytest.raises(S.Refus, match="STRATEGIE_INCONNUE"):
        O.Travailleur(b.s, strategie="SANS_APPROBATION")
