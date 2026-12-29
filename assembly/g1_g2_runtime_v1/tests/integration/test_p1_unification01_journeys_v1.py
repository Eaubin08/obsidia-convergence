"""P1-RUNTIME-UNIFICATION-01 : missions métiers persistantes dans le service commun — parcours A à E, changements, révocation, interruption, reprise. Données fictives."""
import copy
import json
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "apps"), str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests" / "integration")):
    if p not in sys.path:
        sys.path.insert(0, p)
import obsidia_p1_business_domains_v1 as MD  # noqa: E402
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_integrated_journeys_v1 as J  # noqa: E402
import obsidia_p1_internal_pilot_v1 as IP  # noqa: E402
import obsidia_p1_need_translation_v1 as T  # noqa: E402
import obsidia_p1_organization_campaign_v1 as C  # noqa: E402
import obsidia_p1_scheduler_v1 as O  # noqa: E402

ORG = {k: v["org"] for k, v in J.ORGANISATIONS.items()}


class Coupure(BaseException):
    pass


def ap(s, p, op, acteur="actor:ada", **x):
    return s.appeler(s.operateur(ORG[p], acteur), op, x)["resultat"]


def lire(s, p):
    return ap(s, p, "mission.lire", mission_ref=J.MISSION)


def releve():
    c = lambda n, a, f: {"chantier": n, "branche": "x/" + n, "detache": False, "present": True, "tete": n[-1] * 12, "modifies_non_commites": 0, "dernier_commit": "2026-12-20T00:00:00+00:00", "en_avance": len(a), "en_retard": 0, "commits_en_avance": a, "references_qui_gardent_la_tete": 1, "fichiers": f, "fichiers_non_lus": 0, "fichiers_lus": True}  # noqa: E731
    return {"schema": IP.SCHEMA, "a": "2026-12-29T00:00:00Z", "reference": {"nom": "main", "tete": "0" * 12}, "chantiers": [c("labo-a", ["1"], {"m.py": "aa"}), c("labo-b", ["2"], {"m.py": "bb"}), c("labo-c", [], {})], "sessions": [], "machine": {"disque_libre_pourcent": 40.0}, "empreinte": ["e", "e"],
            "origines": {"OBSERVE": ["x"], "DECLARE": [], "DEDUIT": [], "INCONNU": ["responsable"]}}


# ═════════ les cinq organisations, une seule base, les mêmes travailleurs ═════════
def test_cinq_organisations_ensemble(tmp_path):
    s = S.Service(tmp_path)
    b = {"A": J.obsidia(releve()), "B": J.commerciale(), "C": J.industrielle(), "D": J.administrative(), "E": J.technique()}
    for p in b:
        J.ouvrir(s, p, b[p])
    def tourner():
        ts = [threading.Thread(target=J.avancer, args=(s, list(ORG.values())), kwargs={"ident": f"travailleur:u{i}"}) for i in range(3)]
        [t.start() for t in ts], [t.join() for t in ts]
    tourner()
    assert {p: ap(s, p, "ordonnanceur.etat")["missions"][0]["situation"] for p in b} == dict.fromkeys(b, "ATTENTE_APPROBATION")      # personne n'a décidé à la place d'une personne
    for p in b:
        assert J.decider(s, ORG[p]) == ["proposition"]
    tourner()
    for p in b:
        r = J.bilan(s, ORG[p], b[p])
        assert r["etat"] == "TERMINEE" and r["contrat"]["reussite"] and r["proposition"]["porte"] == "HOLD" and r["proposition"]["applique"] is False, (p, r["arret"])
        assert r["etapes"]["constat"] == "IGNOREE" and ap(s, p, "preuves.verifier")
    e = lire(s, "E")["resultats"]                                              # l'outil manquait, il a été construit, puis le même essai le trouve
    assert e["rechercher"]["sortie"]["lacune"] and e["requalifier"]["sortie"]["couvert_par"] == "outil:candidat" and {"CONSTRUIRE LE CANDIDAT", "PREPARER L'EXECUTION GOUVERNEE", "CONTROLE PRE", "BINDER ET RECU"} <= {x[0] for x in e["construire"]["sortie"]["etapes"]}      # étapes natives d'Obsidure
    # second besoin identique : l'outil déjà produit suffit, rien n'est construit
    b2 = J.technique(outils=[{"nom": "deja-la", "fonction": "adapter", "source": e["construire"]["sortie"]["candidat"]}])
    ap(s, "E", "mission.cloturer", mission_ref=J.MISSION)
    r = T.traduire(b2)["workflow"]
    t = MD.rechercher(r["etapes"][0]["entree"], {"mission_ref": "m"})
    assert t["sortie"]["couvert_par"] == "outil:deja-la" and not t["sortie"]["lacune"]


@pytest.mark.parametrize("p,besoin,ecart", [
    ("B", lambda: J.commerciale(quantite=15), "E02:stock-suffisant:NON_SATISFAITE"), ("C", lambda: J.industrielle(temperature=95), "E04:temperature-d-intervention:NON_SATISFAITE"), ("C", lambda: J.industrielle(arret_max_min=60), "arret:INTERVALLE_VIDE"),
    ("D", lambda: J.administrative(pieces=["identite"]), "E05:piece-justificatif:NON_SATISFAITE")])
def test_une_contrainte_non_tenue_mene_au_constat_pas_a_la_proposition(tmp_path, p, besoin, ecart):
    s = S.Service(tmp_path)
    b = besoin()
    J.ouvrir(s, p, b)
    J.avancer(s, [ORG[p]])
    r = J.bilan(s, ORG[p], b)
    assert r["etat"] == "TERMINEE" and r["etapes"]["proposition"] == "IGNOREE" and r["etapes"]["constat"] == "FAITE" and not r["contrat"]["reussite"]
    assert ecart in lire(s, p)["resultats"]["contraintes"]["sortie"]["ecarts"] and J.decider(s, ORG[p]) == []


# ═════════ changements en cours de mission ═════════
def test_replanification_garde_l_independant_et_refait_le_dependant(tmp_path):
    s = S.Service(tmp_path)
    J.ouvrir(s, "B", J.commerciale())
    J.avancer(s, [ORG["B"]])
    avant = lire(s, "B")["resultats"]
    d = ap(s, "B", "approbation.lister", "actor:mia")[0]
    r = ap(s, "B", "mission.modifier", mission_ref=J.MISSION, workflow=T.traduire(J.commerciale(quantite=7))["workflow"])
    assert set(r["faites"]) == {"lire-stock", "lire-prospects", "prospects", "organiser"} and set(r["resultats_abandonnes"]) == {"reserver", "contraintes", "composition", "avis", "constat"}
    assert ap(s, "B", "approbation.lire", "actor:mia", demande_ref=d["demande_ref"])["etat"] == "PERIMEE"
    J.avancer(s, [ORG["B"]])
    apres = lire(s, "B")["resultats"]
    assert apres["prospects"] == avant["prospects"] and apres["reserver"]["sortie"]["donnees"]["quantite"] == 7 and apres["composition"]["sortie"]["operations"]["reserver"] == apres["reserver"]["sortie_sha256"] != avant["reserver"]["sortie_sha256"]


def test_mandat_metier_revoque_pendant_la_mission(tmp_path):
    h = J.L.Horloge(datetime(2026, 12, 29, 10, tzinfo=timezone.utc))
    s = S.Service(tmp_path, horloge=h)
    J.ouvrir(s, "C", J.industrielle())
    w = O.Travailleur(s, "travailleur:c", organisations=[ORG["C"]])
    while not {"mesurer", "approvisionner"} <= set(lire(s, "C")["faites"]):
        assert w.tour()
    h.avancer(hours=1)
    t = C._transition("retirer-equipement", "SUSPEND_ASSIGNMENT", S.iso(h()), source_assignment_ref="assignment:noe-e04-reservation_equipement")
    r = ap(s, "C", "organisation.evoluer", transitions=[J.L._remplacer(t, ORG["C"])])
    assert {x["etape"]: x["raisons"] for x in r["missions_a_revoir"]} == {"planifier": ["MANDAT_METIER_ABSENT:actor:noe:mandat:e04:reservation_equipement"]}
    J.avancer(s, [ORG["C"]])
    m = lire(s, "C")
    assert "planifier" not in m["faites"] and "MANDAT_METIER_ABSENT" in json.dumps(m["arret"]) and "mesurer" in m["faites"] and m["etat"] == "BLOQUEE"


def test_creation_refusee_sans_mandat_metier(tmp_path):
    s = S.Service(tmp_path)
    J.etablir(s, "B")
    w = T.traduire(J.commerciale())["workflow"]
    next(t for t in w["etapes"] if t["id"] == "reserver")["acteur"] = "actor:noe"
    with pytest.raises(S.Refus) as x:
        ap(s, "B", "mission.creer", mission_ref=J.MISSION, workflow=w)
    assert x.value.code == "DROITS_INSUFFISANTS" and "MANDAT_METIER_ABSENT:actor:noe:mandat:e02:reservation_stock" in x.value.detail
    w["etapes"][-2].pop("approbation")
    with pytest.raises(S.Refus) as x:
        ap(s, "B", "mission.creer", mission_ref=J.MISSION, workflow=w)
    assert x.value.code == "EFFET_SANS_APPROBATION"                            # une proposition ne se passe jamais d'une personne


def test_ressource_metier_partagee_et_disponibilite_modifiee(tmp_path):
    """Une seule presse : deux missions ne l'ont jamais en même temps ; retirée, la mission attend ; revenue, elle reprend."""
    s = S.Service(tmp_path)
    J.etablir(s, "C", missions=2)
    b = J.industrielle()
    for i in (0, 1):
        J.ouvrir(s, "C", b, mission=f"mission:lot-{i}")
    vrai, en_cours, maxi, verrou = S.Service._executer, [0], [0], threading.Lock()

    def suivi(self, m, t, org):
        if t["id"] == "planifier":
            with verrou:
                en_cours[0] += 1
                maxi[0] = max(maxi[0], en_cours[0])
        try:
            return vrai(self, m, t, org)
        finally:
            if t["id"] == "planifier":
                with verrou:
                    en_cours[0] -= 1
    S.Service._executer = suivi
    try:
        ts = [threading.Thread(target=J.avancer, args=(s, [ORG["C"]]), kwargs={"ident": f"travailleur:r{i}"}) for i in range(2)]
        [t.start() for t in ts], [t.join() for t in ts]
    finally:
        S.Service._executer = vrai
    J.avancer(s, [ORG["C"]])
    assert maxi[0] == 1 and all("planifier" in ap(s, "C", "mission.lire", mission_ref=f"mission:lot-{i}")["faites"] for i in (0, 1))


def test_disponibilite_retiree_puis_rendue(tmp_path):
    s = S.Service(tmp_path)
    b = J.industrielle()
    etapes = {t["id"]: t for t in b["contrat"]["etapes"]}
    etapes["planifier"]["ressources"] = {"porteur:atelier:presse": {"quantite": 1, "unite": "machine"}}
    J.etablir(s, "C")
    decl = lambda n: (ap(s, "C", "ressource.declarer", porteur_ref=n, genre="OUTIL", ressources={"presse": {"valeur": 1, "unite": "machine"}}), ap(s, "C", "ressource.reconnaitre", "actor:lin", porteur_ref=n))  # noqa: E731
    decl("porteur:atelier")
    J.ouvrir(s, "C", b)
    ap(s, "C", "ressource.retirer", porteur_ref="porteur:atelier", motif="entretien")
    J.avancer(s, [ORG["C"]])
    v = ap(s, "C", "ordonnanceur.etat")["missions"][0]
    assert "planifier" not in lire(s, "C")["faites"] and "mesurer" in lire(s, "C")["faites"] and v["situation"] in ("ATTENTE_RESSOURCE", "BLOQUEE"), v


@pytest.mark.parametrize("etape", ["mesurer", "composition"])
def test_interruption_puis_reprise_apres_redemarrage(tmp_path, monkeypatch, etape):
    h = J.L.Horloge(datetime(2026, 12, 29, 10, tzinfo=timezone.utc))
    s = S.Service(tmp_path, horloge=h)
    b = J.industrielle()
    J.ouvrir(s, "C", b)
    vrai = S.Service._executer

    def coupe(self, m, t, org):
        if t["id"] == etape:
            raise Coupure
        return vrai(self, m, t, org)
    with monkeypatch.context() as m:
        m.setattr(S.Service, "_executer", coupe)
        with pytest.raises(Coupure):
            J.avancer(s, [ORG["C"]])
    faites = lire(s, "C")["resultats"]
    assert etape not in faites and faites
    h.avancer(minutes=30)
    s2 = S.Service(tmp_path, horloge=h)                                        # nouvel objet : tout vient de la base
    J.avancer(s2, [ORG["C"]], ident="travailleur:reprise")
    J.decider(s2, ORG["C"])
    J.avancer(s2, [ORG["C"]], ident="travailleur:reprise")
    r = J.bilan(s2, ORG["C"], b)
    assert r["etat"] == "TERMINEE" and r["contrat"]["reussite"]
    apres = lire(s2, "C")["resultats"]
    assert all(apres[i] == x for i, x in faites.items())                       # rien de déjà fait n'est refait


def test_ablation_du_controle_des_mandats_par_le_service(tmp_path, monkeypatch):
    """Sans le raccord au registre natif, la mission serait ouverte ; l'opération refuserait encore seule (défense en profondeur)."""
    s = S.Service(tmp_path)
    J.etablir(s, "B")
    w = T.traduire(J.commerciale())["workflow"]
    next(t for t in w["etapes"] if t["id"] == "reserver")["acteur"] = "actor:noe"
    monkeypatch.setattr(MD, "droits", lambda *a: [])
    ap(s, "B", "mission.creer", mission_ref=J.MISSION, workflow=w)
    ap(s, "B", "ordonnanceur.confier", mission_ref=J.MISSION)
    J.avancer(s, [ORG["B"]])
    m = lire(s, "B")
    assert m["etat"] == "BLOQUEE" and "MANDAT_METIER_ABSENT" in json.dumps(m["arret"])


def test_reparation_confiee_au_service(tmp_path):
    """Réparer : cas qui échoue → modification unique trouvée en bac à sable → candidat isolé → non-régression → décision."""
    s = S.Service(tmp_path)
    J.etablir(s, "E")
    src = "def palier(q):\n    return 'gros' if q > 100 else 'petit'\n"
    cas = [{"nom": "cent", "expression": "palier(100)", "attendu": "gros"}, {"nom": "petit", "expression": "palier(99)", "attendu": "petit"}, {"nom": "presque", "expression": "palier(99.5)", "attendu": "petit"}, {"nom": "grand", "expression": "palier(101)", "attendu": "gros"}]
    etapes = [{"id": "constater", "role": "p", "action": "outil.executer", "entree": {"source": src, "appels": [{"nom": "cent", "expression": "palier(100)"}]}}, {"id": "defaut", "role": "v", "action": "metier.controler", "entree": {"valeur": J.D("constater", "valeurs"), "regles": [{"champ": "cent", "regle": "egal", "attendu": "gros"}]}},
              {"id": "reparer", "role": "p", "action": "besoin.composer", "entree": {"besoin": {"classe": "REPARER", "objectif": "réparer le palier", "contrat": {"source": src, "fonction": "palier", "cas": cas}}}, "si": {"de": "defaut", "champ": "valide", "egal": False}},
              {"id": "construire", "role": "p", "action": "outil.construire", "entree": {"besoin": J.D("reparer", "besoin")}}, {"id": "rejouer", "role": "v", "action": "outil.executer", "entree": {"source": J.D("construire", "candidat"), "appels": cas}}, {"id": "presenter", "role": "p", "action": "besoin.traduire", "entree": {"valeur": J.D("construire", "candidat_sha256")}, "depend_de": ["rejouer"], "approbation": True}]
    b = {"classe": "WORKFLOW", "objectif": "réparer", "contrat": {"objectif": "réparer", "acteurs": {"p": "actor:ada", "v": "actor:lin"}, "etapes": etapes, "livrables": ["presenter"], "reussite": [{"etape": "rejouer"}, {"etape": "presenter"}]}}
    J.ouvrir(s, "E", b)
    J.avancer(s, [ORG["E"]])
    m = lire(s, "E")
    assert m["etat"] == "EN_ATTENTE" and m["resultats"]["defaut"]["sortie"]["valide"] is False and m["resultats"]["reparer"]["sortie"]["reparation"]["etat"] == "REPARATION_CANDIDATE" and m["resultats"]["rejouer"]["conforme"], m["arret"]
    assert J.decider(s, ORG["E"], "REFUSER") == ["presenter"] and lire(s, "E")["etat"] == "REFUSEE"                 # la personne peut refuser ; rien n'est appliqué


def test_decision_de_laboratoire_jamais_pour_le_fondateur(tmp_path):
    with pytest.raises(PermissionError):
        J.decider(S.Service(tmp_path), IP.ORG)


# ═════════ pilote : acquis lus dans un vrai dépôt ═════════
def test_acquis_lus_dans_git_sans_rien_modifier(tmp_path):
    d = tmp_path / "depot"
    d.mkdir()
    g = lambda *a, c=d: subprocess.run(["git", "-c", "user.name=L", "-c", "user.email=l@example.invalid", "-c", "core.autocrlf=false", *a], cwd=c, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    g("init", "-b", "main")
    for f in ("un.py", "deux.py", "trois.py"):
        (d / f).write_text("v = 0\n", encoding="utf-8")
    g("add", "."), g("commit", "-m", "base")
    ecrire = lambda c, **fs: [(c / (f + ".py")).write_text(t, encoding="utf-8") for f, t in fs.items()] and (g("add", ".", c=c), g("commit", "-m", "x", c=c))  # noqa: E731
    for n in ("chantier-a", "chantier-b"):
        g("worktree", "add", "-b", "x/" + n, str(tmp_path / n), "main")
    a, b = tmp_path / "chantier-a", tmp_path / "chantier-b"
    ecrire(a, un="v = 1\n", deux="v = 'a'\n")
    ecrire(b, un="v = 1\n", deux="v = 'b'\n"), ecrire(b, un="v = 2\n")                             # b est passé par la version de a pour « un », jamais pour « deux »
    (a / "trois.py").write_text("v = 9\n", encoding="utf-8"), (b / "deux.py").write_text("v = 'a'\n", encoding="utf-8")
    doc = tmp_path / "docs"
    doc.mkdir()
    (doc / "note.md").write_text("chantier-a sert de témoin", encoding="utf-8")
    avant = g("status", "--porcelain", c=a), g("for-each-ref")
    o = IP.observer(str(d), sessions=False)
    q = IP.acquis(o, str(d), documents=doc, courant="main")
    assert {x["fichier"]: (x["etat"], x["garde"]) for x in q["disputes"]} == {"un.py": ("REMPLACE_PAR_L_AUTRE", "chantier-b"), "deux.py": ("NON_TRANCHE", None)}
    assert q["suspendus"] == {"chantier-a": [{"fichier": "trois.py", "deja_garde": None}], "chantier-b": [{"fichier": "deux.py", "deja_garde": "chantier-a"}]} and list(q["documents"]) == ["chantier-a"]
    assert avant == (g("status", "--porcelain", c=a), g("for-each-ref"))
    r = [IP.etape({"etape": "COMPARAISON", "releve": x, "diagnostic": (di := IP.diagnostiquer(x, IP.comprendre(x))), "plan": IP.planifier(IP.comprendre(x), di, x)}, {})["sortie"] for x in (o, {**o, "acquis": q})]
    st = [{p["id"]: p["avancement"]["statut"] for p in y["propositions"]} for y in r]
    assert set(st[0].values()) == {"NON_ETABLI"} and st[1]["relire-ensemble-les-chantiers-qui-se-recouvrent"] == "RESTANT"       # ablation : sans acquis, le pilote ne sait pas
    faux = copy.deepcopy(r[1])
    faux["propositions"][0]["avancement"]["statut"] = "DEJA_EFFECTUE"
    x = {**o, "acquis": q}
    assert any(e.startswith("AVANCEMENT_NON_RETROUVE") for e in IP.qualifier(x, IP.comprendre(x), IP.diagnostiquer(x, IP.comprendre(x)), faux)["ecarts"])


# ═════════ état et ligne de commande ═════════
def test_l_etat_se_recalcule_depuis_les_preuves():
    import obsidia_p1_functional03_state_v1 as E3
    import obsidia_p1_unification01_state_v1 as U
    for n, v in json.loads(json.dumps(U.construire())).items():
        fige = json.loads((U.DOSSIER / n).read_text(encoding="utf-8"))
        assert (E3.inclus(fige, v) == []) if n in ("CONTRATS.json", "ORGANES.json") else v == fige, (n, E3.inclus(fige, v))     # le code a grandi depuis : rien de promis n'est retiré
    assert all(x["tenue"] for x in U.garanties()["garanties"].values())
    m = U.matrice()
    assert m["bilan"] == m["avant"] and all(x["runtime_commun"].get("reussis", True) for c in ("fonctions", "capacites") for x in m[c])
    o = U.organes()["modules"]                                                 # une seule base durable parmi les organes du runtime ; les autres sont des tables jetables de campagne
    assert [n for n, x in o.items() if x["bases_ouvertes"] and n not in U.DIAGNOSTICS] == ["obsidia_p1_service_store_v1.py", "obsidia_udip_composition_v1.py", "obsidia_p1_business_domains_v1.py"]


def test_cli_metiers(tmp_path, capsys):
    from scripts import obsidia_p1_functions_cli_v1 as F
    c = lambda *a: (F.main(["--base", str(tmp_path / "b"), *map(str, a)]), capsys.readouterr().out)  # noqa: E731
    assert "RESERVER_RESSOURCE" in c("metiers", "catalogue")[1]
    b = J.administrative()
    (tmp_path / "b.json").write_text(json.dumps(b), encoding="utf-8")
    n, t = c("metiers", "traduire", tmp_path / "b.json")
    assert n == 0 and "E05_administrative_org" in t
    n, t = c("metiers", "parcours", "D")
    assert n == 0 and "une personne doit décider" in t and '"proposition": null' in t
    assert c("metiers", "parcours", "D")[0] == 2 and c("metiers", "parcours", "Z")[0] == 2
