"""P1-FUNCTIONAL-02 : charge progressive et bornée, comparaison de stratégies d'ordonnancement. Organisations FICTIVES, processus réels, heure réelle.

Chaque palier s'arrête de lui-même. Les chiffres valent pour ce poste, sa charge du moment et ces étapes légères ; rien n'est extrapolé.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

import obsidia_p1_client_service_v1 as S
import obsidia_p1_scheduler_v1 as O
import obsidia_p1_service_lab_v1 as L

PALIERS = ((1, 3, 3, 1), (2, 4, 4, 2), (4, 6, 5, 2), (6, 8, 5, 3))           # organisations, missions, étapes, travailleurs
_T = lambda x: S.I._time(x).timestamp()  # noqa: E731


def _oter(d: Path) -> None:
    """Dossier jetable créé ici ; les objets Git y sont en lecture seule sous Windows."""
    def forcer(f, chemin, _):
        os.chmod(chemin, stat.S_IWRITE)
        f(chemin)
    if d.exists():
        shutil.rmtree(d, onexc=forcer)


def preparer(d: Path, orgs: int, missions: int, etapes: int, *, dependantes: bool = True, priorites: bool = False) -> S.Service:
    s = S.Service(d)
    for o in range(orgs):
        org = f"org:charge-{o}"
        L.etablir(s, org, missions_en_plus=missions)
        s.fixer_quotas(org, requetes_par_minute=100_000, missions_ouvertes=missions + 5, executions_par_heure=100_000)
        q = s.operateur(org, "actor:ada")
        for i in range(missions):
            w = {"etapes": [{"id": f"e{k}", "fonction": "organisation.examiner" if k % 3 == 0 else "besoin.traduire", "entree": {} if k % 3 == 0 else {"valeur": {"o": o, "i": i, "k": k}}, "depend_de": [f"e{k - 1}"] if k else [], **({"ressources": {"tool:desk": {"quantite": 1, "unite": "poste"}}} if k == 1 else {})} for k in range(etapes)]}
            s.appeler(q, "mission.creer", {"mission_ref": f"mission:lot-{i}", "workflow": w})
            s.appeler(q, "ordonnanceur.confier", {"mission_ref": f"mission:lot-{i}", "priorite": (9 if i % 4 == 0 else 2) if priorites else 5, "apres": [{"mission_ref": f"mission:lot-{i - 1}"}] if dependantes and i % 3 == 2 else []})
    return s


def _lancer(s: S.Service, d: Path, n: int, strategie: str = "EQUITABLE", plafond_s: float = 90) -> tuple[float, list[dict], float]:
    """Travailleurs en processus séparés ; mémoire relevée chez eux."""
    import psutil
    t0, pic = time.time(), 0
    ps = O.demarrer(d, nombre=n, strategie=strategie, duree_max_s=plafond_s, inactif_max_s=3)
    while any(p["processus"].poll() is None for p in ps):
        for p in ps:
            try:
                pic = max(pic, psutil.Process(p["pid"]).memory_info().rss)
            except psutil.Error:
                pass
        time.sleep(0.2)
    return t0, [json.loads((d / "ordonnanceur" / (p["id"].split(":")[1] + ".log")).read_text(encoding="utf-8").splitlines()[-1]) for p in ps], pic / 1e6


def _lire(s: S.Service, t0: float) -> dict:
    """Mesures tirées de l'historique immuable, pas des déclarations des travailleurs."""
    faites, refus, fins, attente, lat, prises, par_org = 0, 0, [], [], [], 0, {}
    for org in s.magasin.organisations():
        e = s.espace(org, "mesure")
        for m in e.lister("mission"):
            vs = e.versions("mission", m["ref"])
            pr = [v for v in vs if v["corps"]["en_cours"]]
            prises += len(pr)
            faites += len(m["corps"]["resultats"])
            fins.append((org, m["ref"], m["corps"]["etat"], _T(m["a"])))
            attente.append(_T(pr[0]["a"]) - t0 if pr else None)
            lat += [r["duree_s"] for r in m["corps"]["resultats"].values() if r["etat"] == "FAITE"]
        par_org[org] = max(f[3] for f in fins if f[0] == org) - t0
        refus += sum(j["resultat"].startswith("REFUS") for j in e.journal())
    return {"etapes_faites": faites, "prises": prises, "missions_terminees": sum(f[2] == "TERMINEE" for f in fins), "missions": len(fins), "duree_s": round(max(f[3] for f in fins) - t0, 1), "attente_mediane_s": median(a for a in attente if a is not None) if any(a is not None for a in attente) else None, "latence_etape_mediane_s": round(median(lat), 4), "latence_etape_max_s": round(max(lat), 4), "refus": refus, "fin_par_organisation_s": {k: round(v, 1) for k, v in par_org.items()}, "_fins": fins, "_t0": t0}


def palier(orgs: int, missions: int, etapes: int, travailleurs: int) -> dict:
    d = Path(tempfile.mkdtemp(prefix="p1charge_"))
    try:
        t = time.time()
        s = preparer(d, orgs, missions, etapes)
        prep, avant = time.time() - t, s.magasin.chemin.stat().st_size
        t0, ws, mem = _lancer(s, d, travailleurs)
        m = _lire(s, t0)
        actif = max(m["duree_s"], 1)                                         # les dates de l'historique sont à la seconde
        propres = all(not {j["acteur"] for j in s.espace(o, "x").journal()} - {"actor:ada", "operateur:local"} for o in s.magasin.organisations())
        fuite = any(autre in json.dumps([x["corps"] for x in s.espace(o, "x").lister("mission")]) for o in s.magasin.organisations() for autre in s.magasin.organisations() if autre != o)
        attendu = orgs * missions * etapes
        return {"organisations": orgs, "missions": orgs * missions, "etapes": attendu, "travailleurs": travailleurs, **{k: v for k, v in m.items() if k[0] != "_"}, "debit_etapes_par_s": round(m["etapes_faites"] / actif, 2), "preparation_s": round(prep, 1), "cpu_travailleurs_s": round(sum(w["cpu_s"] for w in ws), 1), "memoire_max_par_travailleur_mo": round(mem), "base_mo": [round(avant / 1e6, 2), round(s.magasin.chemin.stat().st_size / 1e6, 2)],
                "octets_ecrits_par_etape": round((s.magasin.chemin.stat().st_size - avant) / attendu), "incidents": [i["code"] for w in ws for i in w["incidents"]], "etapes_par_travailleur": [w["faits"] for w in ws],
                "controles": {"tout_termine": m["missions_terminees"] == m["missions"] and m["etapes_faites"] == attendu, "une_prise_par_etape": m["prises"] == attendu, "aucune_fuite_entre_organisations": not fuite, "journaux_separes": propres}}
    finally:
        _oter(d)


def strategies(noms: tuple = ("EQUITABLE", "PRIORITE", "ANCIENNETE", "COURTE"), *, orgs: int = 2, missions: int = 8, etapes: int = 3) -> dict:
    """Même travail, un travailleur, une organisation chargée et une légère. `SANS_APPROBATION` et `SANS_MANDAT` sont proposées pour vérifier qu'elles sont refusées."""
    out = {}
    for n in noms:
        d = Path(tempfile.mkdtemp(prefix="p1strat_"))
        try:
            s = preparer(d, orgs, missions, etapes, dependantes=False, priorites=True)
            t0, ws, _ = _lancer(s, d, 1, n)
            m = _lire(s, t0)
            prio = [f[3] - t0 for f in m["_fins"] if int(f[1].rsplit("-", 1)[1]) % 4 == 0]
            ordre = [j for o in s.magasin.organisations() for j in [(x["a"], o) for x in s.espace(o, "x").journal() if x["action"] == "mission.avancer"]]
            moitie = [o for _, o in sorted(ordre)[:len(ordre) // 2]]
            out[n] = {"duree_s": m["duree_s"], "fin_mediane_des_prioritaires_s": round(median(prio), 1), "attente_mediane_s": round(m["attente_mediane_s"], 1), "part_de_la_premiere_organisation_a_mi_parcours": round(moitie.count("org:charge-0") / len(moitie), 2), "cpu_s": ws[0]["cpu_s"], "etapes": m["etapes_faites"], "termine": m["missions_terminees"] == m["missions"]}
        finally:
            _oter(d)
    refusees = {}
    for n in ("SANS_APPROBATION", "SANS_MANDAT", "SANS_QUALIFICATION"):
        try:
            O.Travailleur(None, strategie=n)
            refusees[n] = "ACCEPTEE"
        except S.Refus as exc:
            refusees[n] = exc.code
    return {"mesures": out, "refusees": refusees, "limite": "un passage par stratégie, dates à la seconde : les écarts de durée inférieurs à quelques secondes ne prouvent rien ; l'ordre de service, lui, est exact"}


# ───────────── pannes, temps de reprise réels ─────────────
_MORT = """import os,sys
sys.path[:0]=[{r!r},{s!r}]
import obsidia_p1_client_service_v1 as S, obsidia_p1_scheduler_v1 as O
from obsidia_p1_service_store_v1 import Espace
s=S.Service({d!r}); vrai=S.Service._executer; ec=Espace.ecrire
def exe(*a):
    if {ou!r}=="pendant": os._exit(9)
    r=vrai(*a); Espace.ecrire=lambda *a,**k: os._exit(9)
    return r
S.Service._executer=exe
O.Travailleur(s,"travailleur:mort",bail_s=3).tour()"""


def pannes() -> dict:
    """Une panne par service neuf. Temps mesuré entre le rétablissement possible et la mission terminée ; le bail (3 s ici, 60 s par défaut) borne la reprise."""
    import sqlite3
    import subprocess

    import obsidia_p1_service_backup_v1 as SB
    org, ref, ici = "org:charge-0", "mission:lot-0", Path(__file__).resolve().parent
    out = {}

    def monde(d, n=2, **k):
        s = preparer(d, 1, n, 3, **k)
        return s, O.Travailleur(s, "travailleur:reprise", bail_s=3), s.operateur(org, "actor:ada")

    def finir(s, t, q, vise=ref, plafond=60):
        t0 = time.monotonic()
        while (m := s.appeler(q, "mission.lire", {"mission_ref": vise})["resultat"])["etat"] != "TERMINEE" and time.monotonic() - t0 < plafond:
            t.tour() or time.sleep(0.1)
        return round(time.monotonic() - t0, 2), m["etat"], len(m["faites"])

    def cas(nom, f):
        d = Path(tempfile.mkdtemp(prefix="p1panne_"))
        try:
            out[nom] = f(d)
        finally:
            _oter(d)

    def mort(ou):
        def f(d):
            s, t, q = monde(d)
            p = subprocess.run([sys.executable, "-c", _MORT.format(r=str(ici), s=str(ici / "scripts"), d=str(d), ou=ou)], capture_output=True)
            r = finir(s, t, q)
            return {"processus_mort": p.returncode == 9, "reprise_s": r[0], "etat": r[1], "etapes": r[2]}
        return f

    def ressource(d):
        s, t, q = monde(d)
        o = s.appeler(q, "organisation.lire", {})["resultat"]["organisation"]["mission_extension"]["resource_observations"]
        poser = lambda ok: s.appeler(q, "organisation.evoluer", {"transitions": [], "missions": {"resource_observations": [x if ok or x["resource_ref"] != "tool:desk" else {**x, "status": "UNAVAILABLE_DECLARED"} for x in o]}})  # noqa: E731
        poser(False)
        while t.tour():
            pass
        arret = s.appeler(q, "mission.lire", {"mission_ref": ref})["resultat"]["etat"]
        poser(True)
        r = finir(s, t, q)
        return {"arret": arret, "reprise_s": r[0], "etat": r[1]}

    def quota(d):
        s, t, q = monde(d)
        s.fixer_quotas(org, executions_par_heure=1)
        while t.tour():
            pass
        s.fixer_quotas(org, executions_par_heure=1000)
        r = finir(s, t, q)
        return {"arret": t.incidents[-1]["code"], "reprise_s": r[0], "etat": r[1], "note": "le travailleur attend 10 s avant de réessayer"}

    def dependance(d):
        s, t, q = monde(d, 3)
        s.appeler(q, "mission.annuler", {"mission_ref": "mission:lot-1", "raison": "panne simulée"})
        while t.tour():
            pass
        x = {m["mission_ref"]: m["situation"] for m in s.appeler(q, "ordonnanceur.etat", {})["resultat"]["missions"]}
        return {"independante": x[ref], "aval": x["mission:lot-2"], "reprise_s": None, "note": "l'aval attend une décision humaine"}

    def incomplet(d):
        s, t, q = monde(d)
        f = next((d / "natif" / s.espace(org, "x").lire("mission", ref)["corps"]["natif"]["dossier"] / "missions").rglob("*.json"))
        f.write_bytes(f.read_bytes()[:40])
        while t.tour():
            pass
        x = {m["mission_ref"]: m["situation"] for m in s.appeler(q, "ordonnanceur.etat", {})["resultat"]["missions"]}
        return {"touchee": x[ref], "autre": x["mission:lot-1"], "reprise_s": None, "note": "quarantaine ; reprise par restauration d'une sauvegarde"}

    def preuve(d):
        s, t, q = monde(d)
        finir(s, t, q)
        SB.sauvegarder(s, d.with_name(d.name + "_sv"))
        c = sqlite3.connect(s.magasin.chemin)
        c.execute("DROP TRIGGER p1c_journal_UPDATE"), c.execute("UPDATE p1c_journal SET corps=replace(corps,'actor:ada','actor:lin') WHERE seq=(SELECT MIN(seq) FROM p1c_journal WHERE corps LIKE '%actor:ada%')")
        if c.total_changes != 1:
            raise RuntimeError("ALTERATION_NON_REALISEE")
        c.commit(), c.close()
        t0 = time.monotonic()
        try:
            s.appeler(q, "preuves.verifier", {})
            code = "NON_DETECTEE"
        except S.Refus as exc:
            code = exc.code
        det, t0 = round(time.monotonic() - t0, 3), time.monotonic()
        try:
            SB.restaurer(d.with_name(d.name + "_sv"), d.with_name(d.name + "_r"))
            r = S.Service(d.with_name(d.name + "_r"))
            SB.reconnaitre(r, par="operateur:essai", sans_temoin="preuve altérée")
            ok = r.appeler(r.operateur(org, "actor:ada"), "preuves.verifier", {})["resultat"]["objets_verifies"]
            return {"detection": code, "detection_s": det, "reprise_s": round(time.monotonic() - t0, 2), "objets_verifies_apres": ok}
        finally:
            for x in ("_sv", "_r"):
                _oter(d.with_name(d.name + x))

    for n, f in (("travailleur_mort_pendant_l_etape", mort("pendant")), ("mort_apres_resultat_avant_ecriture", mort("apres")), ("ressource_retiree", ressource), ("quota_epuise", quota), ("dependance_en_erreur", dependance), ("etat_incomplet", incomplet), ("preuve_alteree", preuve)):
        cas(n, f)
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    r = strategies(tuple(a[1:]) or ("EQUITABLE", "PRIORITE", "ANCIENNETE", "COURTE")) if a and a[0] == "strategies" else pannes() if a and a[0] == "pannes" else palier(*PALIERS[int(a[0])]) if a else [palier(*p) for p in PALIERS]
    print(json.dumps(r, ensure_ascii=False, indent=1))
