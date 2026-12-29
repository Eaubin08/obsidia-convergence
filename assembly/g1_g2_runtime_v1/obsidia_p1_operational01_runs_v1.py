"""P1-OPERATIONAL-01 : exécutions de laboratoire qui produisent les preuves des lots O02 à O07. Organisations FICTIVES, personnes fictives du laboratoire, service réel.

    python obsidia_p1_operational01_runs_v1.py parcours COMMERCE|INDUSTRIE|ADMINISTRATION SORTIE.json
    python obsidia_p1_operational01_runs_v1.py isolation|volume|maintenance|installation SORTIE.json
"""
from __future__ import annotations

import copy
import json
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "scripts")]

import obsidia_p1_client_service_v1 as S
import obsidia_p1_integrated_journeys_v1 as J
import obsidia_p1_operation_v1 as X
import obsidia_p1_operational01_data_v1 as DA
import obsidia_p1_service_backup_v1 as SB
import obsidia_p1_service_lab_v1 as L
import obsidia_p1_service_maintenance_v1 as MT
import obsidia_p1_witness_registry_v1 as W
from obsidia_p1_service_store_v1 import Espace, Magasin, Refus, canon, sha

NATURE = "données et organisations fictives, exécution réelle en laboratoire, décisions prises par une personne fictive"


def client(s, org):
    def a(qui, op, **k):
        return s.appeler(s.operateur(org, "actor:" + qui), op, k)["resultat"]
    return a


def refus(f, *a, **k) -> str:
    """Un refus attendu ; son absence est une erreur de l'essai."""
    try:
        f(*a, **k)
    except Refus as x:
        return x.code
    raise AssertionError("REFUS_ATTENDU_ABSENT")


def _champs_affectation() -> set:
    from obsidia_product_organization_assignments_v1 import _RECORD_FIELDS
    return _RECORD_FIELDS["assignments"]


def mener(s, org: str, ref: str, w: dict) -> dict:
    a = client(s, org)
    a("ada", "mission.creer", mission_ref=ref, workflow=w), a("ada", "ordonnanceur.confier", mission_ref=ref, duree_h=48)
    for _ in range(5):
        J.avancer(s, [org])
        if not J.decider(s, org, laboratoires=(org,)):
            break
    return a("ada", "mission.lire", mission_ref=ref)


def accueil(s, cas: str, org: str | None = None) -> str:
    d = DA.declaration(cas, org)
    X.accueillir(s, d)
    s.fixer_quotas(d["organisation"], requetes_par_minute=100_000, executions_par_heure=10_000)
    return d["organisation"]


def parcours(cas: str) -> dict:
    """De l'accueil à la dernière marche, puis changement de contrainte, de responsabilité et de besoin, suspension, retour, retrait."""
    t0, out = time.time(), {"cas": cas, "paliers": []}
    with tempfile.TemporaryDirectory(prefix="p1op_", ignore_cleanup_errors=True) as t:
        s = S.Service(Path(t) / "s")
        out["accueil"] = {"verification": X.verifier(DA.declaration(cas)), "organisation": (org := accueil(s, cas)), "rejouable": X.accueillir(s, DA.declaration(cas))["etat"]}
        a = client(s, org)
        natif = lambda: a("ada", "organisation.lire")["organisation"]  # noqa: E731
        lab = L.Laboratoire(s)
        avant = a("ada", "accueil.identites")["identites"]["actor:ada"]
        lab.session(org, "actor:ada", principal=X.principal(org, "actor:ada"))
        apres = a("ada", "accueil.identites")
        out["identites"] = {"avant_preuve": avant["authentifiee"], "apres_preuve": apres["identites"]["actor:ada"]["authentifiee"], "sans_preuve": apres["identites"]["actor:lin"]["authentifiee"], "mandats_d_ada": apres["identites"]["actor:ada"]["autorite_reconnue_dans_le_service"]["mandats"], "souveraine": apres["identites"]["actor:ada"]["autorite_souveraine"], "regle": apres["regle"]}
        noms = list(DA.OBJECTIFS)
        for i, n in enumerate(noms):
            r0 = time.time()
            trop_tot = refus(a, "ada", "mission.creer", mission_ref=DA.MISSIONS[noms[i + 1]], workflow=DA.workflow(cas, noms[i + 1], natif())) if i < 5 else None
            m = mener(s, org, DA.MISSIONS[n], DA.workflow(cas, n, natif()))
            if n == "diagnostiquer":
                out["diagnostic"] = m["resultats"]["diagnostic"]["sortie"]
            x = {"palier": X.PALIERS[i], "mission": n, "etat": m["etat"], "arret": m["arret"], "etapes_faites": sum(r["etat"] == "FAITE" for r in m["resultats"].values()), "palier_suivant_avant_preuve": trop_tot, "duree_s": round(time.time() - r0, 1)}
            if i < 6:
                x["passage"] = a("ada", "progression.passer", mission_ref=DA.MISSIONS[n])["palier"]
            out["paliers"].append(x)
        out["dernier_palier"] = {"passage": refus(a, "ada", "progression.passer", mission_ref=DA.MISSIONS["attendre"]), "exploitation_reelle": a("ada", "progression.lire")["exploitation_reelle"]}
        # ── changements ──
        j0, ms0 = a("ada", "preuves.verifier"), {m["mission_ref"]: m for m in (a("ada", "mission.lire", mission_ref=x) for x in DA.MISSIONS.values())}
        ch = {}
        rv = a("ada", "accueil.reviser", motif="plus d'outil nouveau pour l'instant", interdictions=[{"ref": "interdiction:construction", "fonction": "outil.construire", "motif": "contrainte nouvelle"}])
        neuf = DA.workflow(cas, "preparer", natif())
        ch["contrainte"] = {"version": rv["version"], "refus": refus(a, "ada", "mission.modifier", mission_ref=DA.MISSIONS["preparer"], workflow={"etapes": [{**e, **({"entree": {"besoin": {"classe": "APPLICATION"}}, "depend_de": []} if e["id"] == "construire" else {})} for e in neuf["etapes"]]}), "ancienne_lisible": len(s.espace(org, "x").versions("accueil", "accueil"))}
        tr = {"transition_ref": "transition:suppleance-noe", "transition_kind": "SUSPEND_ASSIGNMENT", "effective_at_utc": s._at(), "reference_time_utc": s._at(), "reason_ref": "reason:absence", "scope_refs": ["scope:org"], "provenance_refs": ["declaration:evolution"], "evidence_refs": ["evidence:evolution"], "source_assignment_ref": "assignment:noe-3"}
        try:                                                                  # la personne partirait sans que sa responsabilité soit reprise : refus natif
            a("ada", "organisation.evoluer", transitions=[tr])
            raise AssertionError("DEPART_SANS_REPRISE_ACCEPTE")
        except Refus as x:
            ch["depart_sans_reprise"] = {"refus": x.code, "raisons": x.detail}
        base = next(x for x in natif()["actor_assignment_extension"]["assignments"] if x["assignment_ref"] == "assignment:noe-3")
        champs = _champs_affectation()
        rep = {**tr, "transition_ref": "transition:reprise-noe", "transition_kind": "PERMANENT_REPLACEMENT", "proposed_assignment": {**{k: v for k, v in base.items() if k in champs}, "assignment_ref": "assignment:lin-reprise", "actor_ref": "actor:lin", "valid_from_utc": tr["effective_at_utc"]}}
        ev = a("ada", "organisation.evoluer", transitions=[rep])
        ch["responsabilite"] = {"version": ev["version"], "acteurs_actifs": a("ada", "organisation.lire")["acteurs_actifs"], "missions_a_revoir": ev["missions_a_revoir"], "ancienne_version_lisible": a("ada", "organisation.lire", version=1)["acteurs_actifs"]}
        w = DA.workflow(cas, "observer", natif())
        w["etapes"][1]["entree"]["valeur"]["question"] = "le besoin a changé"
        mo = a("ada", "mission.modifier", mission_ref=DA.MISSIONS["observer"], workflow=w)
        ch["besoin"] = {"resultats_gardes": mo["faites"], "abandonnes": mo["resultats_abandonnes"], "etat": mo["etat"]}
        ch["preuve_ancienne_refusee"] = None
        a("ada", "progression.revenir", palier="PROPOSER", motif="besoin modifié")
        try:
            a("ada", "progression.passer", mission_ref=DA.MISSIONS["proposer"])
        except Refus as x:
            ch["preuve_ancienne_refusee"] = [x.code, x.detail]
        a("lin", "progression.suspendre", motif="doute")
        ch["suspension"] = {"creation_refusee": refus(a, "ada", "mission.reprendre", mission_ref=DA.MISSIONS["attendre"]), "suspendeur_ne_rouvre_pas": refus(a, "lin", "progression.rouvrir", motif="x"), "reouverture": a("mia", "progression.rouvrir", motif="levé")["etat"]}
        ms1 = {r: a("ada", "mission.lire", mission_ref=r) for r in ms0}
        j1 = a("ada", "preuves.verifier")
        out["changements"], out["conservation"] = ch, {"missions_inchangees": sorted(r for r in ms0 if sha(ms0[r]["resultats"]) == sha(ms1[r]["resultats"])), "journal": [j0["journal"], j1["journal"]], "objets_verifies": [j0["objets_verifies"], j1["objets_verifies"]], "historique_des_paliers": [h["geste"] for h in a("ada", "progression.lire")["histoire"]]}
        fin = a("ada", "accueil.retirer", motif="fin de l'essai")
        out["retrait"] = {"etat": fin["etat"], "a_restituer": fin["a_restituer"], "acces_apres": refus(s.operateur, org, "actor:ada"), "limite": fin["limite"]}
    return {"schema": "P1_OPERATIONAL_01_JOURNEY_V1", "nature": NATURE, "le": S.iso(datetime.now(timezone.utc)), **out, "duree_s": round(time.time() - t0, 1), "decision_authority": "KX108_ONLY"}


def isolation(organisations: int = 6, travailleurs: int = 3) -> dict:
    """Plusieurs organisations accueillies dans la même base, mêmes noms de missions, travailleurs réels en concurrence. Chaque séparation est essayée, pas supposée."""
    import obsidia_p1_functional03_runs_v1 as R3
    import obsidia_p1_scheduler_v1 as O
    t0, cas = time.time(), list(DA.CAS)
    with tempfile.TemporaryDirectory(prefix="p1iso_", ignore_cleanup_errors=True) as t:
        s = S.Service(Path(t) / "s")
        orgs = [accueil(s, cas[i % 3], f"org:iso-{i}") for i in range(organisations)]
        marques = {o: sha(o)[:12] for o in orgs}
        prep = time.time()
        for o in orgs:
            a = client(s, o)
            w = {"etapes": [{"id": f"e{k}", "fonction": "besoin.traduire", "entree": {"valeur": {"marque": marques[o], "k": k}}, "depend_de": [f"e{k - 1}"] if k else [], "ressources": {"tool:poste": {"quantite": 1, "unite": "poste"}}} for k in range(4)]}
            for n in ("observer", "diagnostiquer", "proposer"):
                a("ada", "mission.creer", mission_ref=DA.MISSIONS[n], workflow=copy.deepcopy(w)), a("ada", "ordonnanceur.confier", mission_ref=DA.MISSIONS[n], duree_h=24)
        c0, ps = time.time(), O.demarrer(s.dossier, nombre=travailleurs, duree_max_s=300, inactif_max_s=8)
        fini, occupation = {}, []
        try:
            while len(fini) < len(orgs) and time.time() - c0 < 200:
                for o in orgs:
                    e = s.espace(o, "mesure")
                    occupation.append(sum(b["quantite"] for b in e.baux() if b["genre"] == "ressource" and b["ref"] == "tool:poste"))
                    if o not in fini and all(m["corps"]["etat"] == "TERMINEE" for m in e.lister("mission")):
                        fini[o] = round(time.time() - c0, 1)
                time.sleep(0.4)
        finally:
            R3._arreter(ps)
        fuites = []
        for o in orgs:
            texte = json.dumps([x["corps"] for g in ("mission", "ordonnancement", "demande", "mesure") for x in s.espace(o, "x").lister(g)] + s.espace(o, "x").journal(), ensure_ascii=False)
            fuites += [[o, x] for x in orgs if x != o and (marques[x] in texte or x in texte)]
        o1, o2 = orgs[:2]
        a1 = client(s, o1)
        v2 = s.espace(o2, "x").lire("mission", DA.MISSIONS["observer"])["sha"]
        s.inscrire(o1, "principal:seul", "actor:zoe", ["LIRE"])
        q1 = s.operateur(o1, "actor:ada")
        essais = {"acteur_inscrit_ailleurs": refus(s.operateur, o2, "actor:zoe"), "organisation_en_parametre": refus(a1, "ada", "mission.lire", mission_ref=DA.MISSIONS["observer"], organisation_ref=o2), "deposer_l_organisation_d_un_autre": refus(s.appeler, q1, "organisation.deposer", {"organisation": X.compiler(DA.declaration(cas[1], o2))})}
        L_ = L.Laboratoire(s)
        essais["session_pour_une_autre_organisation"] = refus(L_.session, o2, "actor:ada", principal=X.principal(o1, "actor:ada"))
        s.fixer_quotas(o1, requetes_par_minute=0)
        essais["quota_epuise_ici"], autre = refus(a1, "ada", "etat"), client(s, o2)("ada", "etat")["quotas"]["requetes_par_minute"]
        s.fixer_quotas(o1, requetes_par_minute=100_000)
        a1("ada", "accueil.retirer", motif="sortie")
        apres = client(s, o2)("ada", "preuves.verifier")
        r = {"organisations": organisations, "travailleurs": travailleurs, "missions": 3 * len(orgs), "etapes": 12 * len(orgs), "accueil_s": round(prep - t0, 1), "terminees": len(fini) == len(orgs), "fin_par_organisation_s": fini, "fuites": fuites, "poste_partage_maximum": max(occupation), "poste_capacite": 2, "essais_de_franchissement": essais, "quota_de_l_autre_intact": autre,
             "retrait_d_une_organisation": {"autre_intacte": s.espace(o2, "x").lire("mission", DA.MISSIONS["observer"])["sha"] == v2, "preuves_de_l_autre": apres}, "restitution_separee": {o: {"missions": len(s.espace(o, "x").lister("mission")), "journal": len(s.espace(o, "x").journal())} for o in orgs},
             "ressources_partagees_entre_organisations": "AUCUNE : chaque organisation déclare ses propres outils ; un même outil physique partagé entre deux organisations n'est pas arbitré par le service"}
    return {"schema": "P1_OPERATIONAL_01_ISOLATION_V1", "nature": NATURE, "le": S.iso(datetime.now(timezone.utc)), **r, "duree_s": round(time.time() - t0, 1)}


def _med(f, k: int = 15) -> float:
    l = []
    for i in range(k):
        a = time.perf_counter()
        f(i)
        l.append((time.perf_counter() - a) * 1000)
    return round(statistics.median(l), 2)


def volume() -> dict:
    """Ce que coûte une écriture selon le volume, avec et sans l'index ; puis écritures concurrentes par des processus distincts."""
    import subprocess
    h, corps, out = lambda: datetime.now(timezone.utc), {"t": "x" * 4000}, {}
    with tempfile.TemporaryDirectory(prefix="p1vol_", ignore_cleanup_errors=True) as t:
        for nom in ("schema_1", "schema_2"):
            m = Magasin(Path(t) / (nom + ".db"))
            if nom == "schema_1":
                with m.tx() as c:
                    c.execute("DROP INDEX p1c_objets_volume")
            e, n, l = Espace(m, "org:vol", "x", h), 0, []
            e.ecrire("quotas", "quotas", {"objets": 10**6, "octets": 10**9}, attendu=0)
            for palier in (100, 1000, 5000):
                with m.tx() as c:
                    for i in range(n, palier):
                        x = {"org": "org:vol", "genre": "g", "ref": f"r{i}", "version": 1, "corps": corps, "auteur": "x", "a": "2026-01-01T00:00:00Z", "precedent": None}
                        c.execute("INSERT INTO p1c_objets VALUES(?,?,?,?,?,?,?,?,?)", ("org:vol", "g", f"r{i}", 1, canon(corps), "x", x["a"], None, sha(x)))
                n = palier
                l.append({"objets": palier, "ecrire_ms": _med(lambda i: e.ecrire("w", f"{palier}-{i}", corps, attendu=0)), "lire_ms": _med(lambda i: e.lire("g", "r5")), "journaliser_ms": _med(lambda i: e.journaliser({"x": 1})), "base_mo": round(m.chemin.stat().st_size / 1e6, 1)})
            out[nom] = l
        code = "import sys,time;sys.path[:0]=[sys.argv[1]]\nfrom obsidia_p1_service_store_v1 import *\nh=lambda:datetime.now(timezone.utc)\ne=Espace(Magasin(sys.argv[2]),'org:c'+sys.argv[3],'x',h)\nn=0;m=0;t=time.time()\nwhile time.time()-t<5:\n a=time.time();e.ecrire('g',str(n),{'t':'x'*2000},attendu=0);m=max(m,time.time()-a);n+=1\nprint(n,round(m*1000))"
        conc = []
        for k in (1, 2, 4):
            ps = [subprocess.Popen([sys.executable, "-c", code, str(Path(__file__).resolve().parent), str(Path(t) / f"c{k}.db"), str(i)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(k)]
            r = [p.communicate() for p in ps]
            v = [x[0].split() for x in r]
            conc.append({"processus": k, "ecritures_par_s": round(sum(int(x[0]) for x in v if x) / 5, 1), "attente_max_ms": max((int(x[1]) for x in v if x), default=None), "echecs": sum(p.returncode != 0 for p in ps)})
        out["concurrence"] = conc
    return {"schema": "P1_OPERATIONAL_01_VOLUME_V1", "nature": "données synthétiques, mesures réelles sur ce poste, sous sa charge du moment", "le": S.iso(datetime.now(timezone.utc)), "infrastructure": "SQLite local, journal « delete », un seul écrivain à la fois", **out}


def maintenance() -> dict:
    """Base ancienne garnie → sauvegarde → migration → travail → sauvegarde → incident → retour, avec un accès retiré entre-temps."""
    import sqlite3
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="p1mnt_", ignore_cleanup_errors=True) as t:
        t = Path(t)
        s = S.Service(t / "s")
        org = accueil(s, "COMMERCE")
        a = client(s, org)
        mener(s, org, DA.MISSIONS["observer"], DA.workflow("COMMERCE", "observer", a("ada", "organisation.lire")["organisation"]))
        c = sqlite3.connect(s.magasin.chemin)
        c.execute("DROP INDEX p1c_objets_volume"), c.execute("DELETE FROM p1c_meta WHERE cle='schema'"), c.commit(), c.close()
        s = S.Service(t / "s")
        a = client(s, org)
        e0, res = MT.etat(s), sha(a("ada", "mission.lire", mission_ref=DA.MISSIONS["observer"])["resultats"])
        sauve = SB.sauvegarder(s, t / "b1")
        mig = MT.migrer(s, t / "b1")
        e1 = MT.etat(s)
        garde = sha(a("ada", "mission.lire", mission_ref=DA.MISSIONS["observer"])["resultats"]) == res
        a("ada", "progression.passer", mission_ref=DA.MISSIONS["observer"])
        s.inscrire(org, X.principal(org, "actor:noe"), "actor:noe", ["LIRE"], actif=False)
        rev = MT.revenir(s, t / "b1", t / "retour")
        r = S.Service(t / "retour")
        b = client(r, org)
        out = {"avant": e0, "sauvegarde": {k: sauve[k] for k in ("compteur", "fichiers", "octets")}, "migration": mig, "apres": e1, "resultats_conserves": garde,
               "retour": {"schema_de_la_base": r.magasin.version(), "report_d_autorite": rev["report_d_autorite"], "etat_quitte": rev["etat_quitte"], "ecriture_avant_reconnaissance": refus(b, "ada", "progression.passer", mission_ref=DA.MISSIONS["observer"]), "acces_retire_reste_ferme": refus(r.operateur, org, "actor:noe")}}
        SB.reconnaitre(r, par="operateur:essai", sans_temoin="essai de retour, aucun témoin reconnu")
        out["retour"]["apres_reconnaissance"] = {"preuves": b("ada", "preuves.verifier"), "resultats_conserves": sha(b("ada", "mission.lire", mission_ref=DA.MISSIONS["observer"])["resultats"]) == res, "palier": b("ada", "progression.lire")["palier"], "tete": W.tete(W.reperes(r.magasin))[0]}
        c = sqlite3.connect(r.magasin.chemin)
        c.execute("INSERT OR REPLACE INTO p1c_meta VALUES('schema','{\"version\":99}')"), c.commit(), c.close()
        out["incompatibilite"] = refus(S.Service, t / "retour")
    return {"schema": "P1_OPERATIONAL_01_MAINTENANCE_V1", "nature": NATURE, "le": S.iso(datetime.now(timezone.utc)), **out, "duree_s": round(time.time() - t0, 1)}


def installation(ancien: str = "549f340", neuf: str = "HEAD") -> dict:
    """Dossier isolé, profil neutre : paquet de FUNCTIONAL-03 installé et garni, mis à jour vers le candidat, tué à chaque étape, redescendu, désinstallé."""
    import os
    import subprocess

    from concurrent.futures import ThreadPoolExecutor

    import obsidia_p1_package_v1 as PQ
    t0, depot = time.time(), Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="p1ins_", ignore_cleanup_errors=True) as t:
        t = Path(t)
        with ThreadPoolExecutor(3) as ex:
            a, b, b2 = ex.map(lambda x: PQ.construire(depot, t / x[0], commit=x[1]), (("a.zip", ancien), ("b.zip", neuf), ("b2.zip", neuf)))
        r = t / "un dossier avec espaces" / "P1"
        r.parent.mkdir()
        i = PQ.installer(t / "a.zip", r)
        neutre = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "PATHEXT", "COMSPEC", "TEMP", "TMP", "APPDATA", "NUMBER_OF_PROCESSORS")} | {"USERPROFILE": str(t / "profil"), "HOME": str(t / "profil")}
        (t / "profil").mkdir()

        def p1(*x):
            p = subprocess.run([sys.executable, str(r / "p1.py"), *x], env=neutre, cwd=str(t), capture_output=True, text=True, encoding="utf-8", errors="replace")
            return p.returncode, "\n".join(l for l in ((p.stdout or "") + (p.stderr or "")).splitlines() if "KERNEL_TRACE" not in l)
        ligne = lambda x: {"code": x[0], "fin": x[1].strip().splitlines()[-1][:160] if x[1].strip() else ""}  # noqa: E731
        cmds = {"zones": p1("zones"), "service modele": p1("fonctions", "service", "modele", "--dossier", str(t / "m")), "metiers catalogue": p1("fonctions", "metiers", "catalogue")}
        base = r / "donnees" / "labo" / "service"
        garnir = "import obsidia_p1_service_lab_v1 as L\nfrom obsidia_p1_client_service_v1 import Service\ns=Service(sys.argv[2]);L.etablir(s,'org:alpha')\nq=s.operateur('org:alpha','actor:ada')\ns.appeler(q,'mission.creer',{'mission_ref':'mission:relecture','workflow':L.workflow_simple()});s.appeler(q,'mission.avancer',{'mission_ref':'mission:relecture'})\nprint(json.dumps(s.appeler(q,'preuves.verifier')['resultat']))"
        lire = "from obsidia_p1_client_service_v1 import Service\ns=Service(sys.argv[2]);q=s.operateur('org:alpha','actor:ada')\nm=s.appeler(q,'mission.lire',{'mission_ref':'mission:relecture'})['resultat']\nprint(json.dumps({'etat':m['etat'],'faites':m['faites'],'journal':s.appeler(q,'preuves.verifier')['resultat']['journal']}))"
        garni, avant = PQ._p1(r, i["version"], garnir, str(base)), PQ._p1(r, i["version"], lire, str(base))
        # tué juste après chaque étape : la version d'avant reste celle qui sert
        tue = "import sys,os;sys.path[:0]=[sys.argv[1],sys.argv[1]+'/scripts'];import obsidia_p1_package_v1 as P\nP.mettre_a_jour(sys.argv[2],sys.argv[3],apres=lambda n:os._exit(9) if n==sys.argv[4] else None)"
        arrets = {}
        for e in PQ.ETAPES[:-1]:
            p = subprocess.run([sys.executable, "-c", tue, str(Path(__file__).resolve().parent), str(t / "b.zip"), str(r), e], env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True)
            x = PQ.etat(r)
            arrets[e] = {"processus_tue": p.returncode == 9, "etat": x["etat"], "suite": x["suite"], "version_servie_inchangee": x["version"] == i["version"], "donnees_lisibles": PQ._p1(r, x["version"], lire, str(base)).get("etat") == avant["etat"]}
        maj = PQ.mettre_a_jour(t / "b.zip", r)
        apres = PQ._p1(r, maj["vers"], lire, str(base))
        cmds |= {"maintenance etat": p1("fonctions", "maintenance", "etat"), "accueil modele": p1("fonctions", "accueil", "modele", "--sortie", str(t / "acc.json")), "accueil verifier": p1("fonctions", "accueil", "verifier", str(t / "acc.json")), "accueil accueillir": p1("fonctions", "accueil", "accueillir", str(t / "acc.json")), "progression": p1("fonctions", "service", "appeler", "progression.lire", "--organisation", "org:o1-librairie", "--acteur", "actor:ada"),
                 "k1-etat": p1("fonctions", "fondateur", "k1-etat"), "ordonnanceur etat": p1("fonctions", "ordonnanceur", "etat")}
        retour = {}
        try:
            PQ.revenir(r)
        except PQ.PaquetRefuse as x:
            retour["refuse_tant_que_la_base_est_en_schema_2"] = str(x)[:140]
        retour["redescendre"] = [ligne(p1("fonctions", "sauvegarde", "creer", str(t / "sv"))), ligne(p1("fonctions", "maintenance", "migrer", "--sauvegarde", str(t / "sv"), "--vers", "1"))]
        retour["revenu"] = PQ.revenir(r)
        retour["donnees_apres_retour"] = PQ._p1(r, i["version"], lire, str(base))
        # refus
        import zipfile
        alt = t / "altere.zip"
        with zipfile.ZipFile(t / "b.zip") as src, zipfile.ZipFile(alt, "w") as d:
            for n in src.namelist():
                d.writestr(n, src.read(n) + (b"\n#" if n.endswith("obsidia_p1_cli_v1.py") else b""))
        ref = {}
        for nom, f in {"paquet_altere": lambda: PQ.lire_paquet(alt), "deja_installe": lambda: PQ.installer(t / "a.zip", r), "dossier_occupe": lambda: PQ.installer(t / "a.zip", t)}.items():
            try:
                f()
                ref[nom] = "ACCEPTE_A_TORT"
            except PQ.PaquetRefuse as x:
                ref[nom] = str(x)[:80]
        (r / "versions" / i["version"] / "note-ajoutee.txt").write_text("x")
        ref["modification_vue"] = PQ.etat(r)["ecarts"]
        n0 = sum(1 for f in (r / "donnees").rglob("*") if f.is_file())
        de = PQ.desinstaller(r)
        out = {"paquets": {"ancien": a, "candidat": b, "reproductible": b["sha256"] == b2["sha256"]}, "installation": i, "commandes": {k: ligne(v) for k, v in cmds.items()}, "donnees_creees_par_l_ancienne_version": garni, "interruptions": arrets, "mise_a_jour": maj, "missions": {"avant": avant, "apres": apres}, "retour": retour, "refus": ref,
               "desinstallation": {**de, "fichiers_de_donnees": [n0, sum(1 for f in (r / "donnees").rglob("*") if f.is_file())]}, "profil_laisse_intact": [f.name for f in (t / "profil").iterdir()]}
    return {"schema": "P1_OPERATIONAL_01_INSTALL_V1", "nature": "installation réelle dans un dossier isolé de CE poste, profil utilisateur neutre, même Python et mêmes modules ; ni autre poste, ni autre personne", "le": S.iso(datetime.now(timezone.utc)), **out, "duree_s": round(time.time() - t0, 1)}


if __name__ == "__main__":
    n, *r = sys.argv[1:]
    v = {"parcours": parcours, "isolation": isolation, "volume": volume, "maintenance": maintenance, "installation": installation}[n](*r[:-1])
    Path(r[-1]).write_text(json.dumps(v, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    print("écrit", r[-1], v.get("duree_s"))
