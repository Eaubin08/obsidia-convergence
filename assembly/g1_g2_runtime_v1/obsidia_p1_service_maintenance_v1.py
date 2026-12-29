"""P1-OPERATIONAL-01 : maintenance du service persistant — état, migration du schéma, retour arrière sans rendre une autorité retirée.

Complète la sauvegarde et la restauration de FUNCTIONAL-02 sans les remplacer. Une migration tient dans UNE transaction : interrompue, elle n'a pas eu lieu.
Un retour arrière reste soumis à la reconnaissance (témoin ou motif écrit). Aucune autorité souveraine : KX108 seul décide.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import obsidia_p1_service_backup_v1 as SB
import obsidia_p1_witness_registry_v1 as W
from obsidia_p1_service_store_v1 import LISIBLES, MIGRATIONS, TABLES, VERSION, Espace, Magasin, Refus, canon, iso, sha, version_de


def _empreinte(con) -> dict:
    """Contenu des objets et du journal, indépendamment des index."""
    out = {}
    for t, o in (("p1c_objets", "org,genre,ref,version"), ("p1c_journal", "org,seq"), ("p1c_confiance", "emetteur")):
        h, n = hashlib.sha256(), 0
        for r in con.execute(f"SELECT * FROM {t} ORDER BY {o}"):
            h.update(canon(list(r)).encode()), (n := n + 1)
        out[t] = [n, h.hexdigest()]
    return out


def _vivants(m: Magasin, maintenant: float) -> list[str]:
    import obsidia_p1_scheduler_v1 as O
    return [w["id"] for w in m.travailleurs() if O._vie(w, maintenant)in ("ACTIF", "ARRET_DEMANDE")]


def etat(service) -> dict:
    """Lecture seule. Relit toutes les chaînes : une altération s'y voit."""
    m = service.magasin
    con = m._ouvrir()
    try:
        v, integre = version_de(con) or 1, con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        manque = sorted(TABLES - {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")})
        gardes = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%HISTORIQUE_IMMUABLE%'").fetchone()[0] == 4
    finally:
        con.close()
    rep = W.reperes(m)
    n, t = W.tete(rep)
    r = m.meta("restauration")
    return {"schema_de_la_base": v, "schema_du_runtime": VERSION, "lisibles": list(LISIBLES), "migration": "A_JOUR" if v == VERSION else "POSSIBLE" if v in LISIBLES else "INCOMPATIBLE", "integre": integre and not manque and gardes, "tables_absentes": manque, "historique_protege": gardes, "organisations": len(rep), "compteur": n, "tete": t,
            "travailleurs_actifs": len(_vivants(m, time.time())), "octets": m.chemin.stat().st_size, "restauration": r and r["etat"], "maintenance": m.meta("maintenance")}


def migrer(service, sauvegarde: str | Path, *, vers: int = VERSION, pendant=None) -> dict:
    """Exige une sauvegarde intègre de l'état EXACT, aucun travailleur actif, aucune étape en cours. `pendant` : point d'interruption pour les essais."""
    m, de = service.magasin, service.magasin.version()
    if vers not in LISIBLES:
        raise Refus("VERSION_INCONNUE", 400, {"demandee": vers, "lisibles": list(LISIBLES)})
    if de == vers:
        return {"statut": "DEJA_A_JOUR", "version": de}
    s = SB.verifier(sauvegarde)
    if (s["compteur"], s["tete"]) != W.tete(W.reperes(m)):
        raise Refus("SAUVEGARDE_D_UN_AUTRE_ETAT", 409, "refaire une sauvegarde juste avant la migration")
    if x := _vivants(m, time.time()):
        raise Refus("TRAVAILLEURS_ACTIFS", 409, len(x))
    with m.tx() as c:                                                         # verrou exclusif : personne n'écrit pendant la bascule
        if c.execute("SELECT 1 FROM p1c_baux WHERE expire>?", (service.horloge().timestamp(),)).fetchone():
            raise Refus("ETAPE_EN_COURS", 409)
        avant = _empreinte(c)
        for n in (range(de + 1, vers + 1) if vers > de else range(de, vers, -1)):
            c.execute(MIGRATIONS[n][0 if vers > de else 1])
            if pendant:
                pendant(n)
        if _empreinte(c) != avant or c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise Refus("MIGRATION_REFUSEE_CONTENU_CHANGE", 409)
        h = c.execute("SELECT valeur FROM p1c_meta WHERE cle='maintenance'").fetchone()
        passe = json.loads(h[0]) if h else []
        c.execute("INSERT INTO p1c_meta VALUES('schema',?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (canon({"version": vers}),))
        c.execute("INSERT INTO p1c_meta VALUES('maintenance',?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (canon([*passe, {"a": iso(service.horloge()), "de": de, "vers": vers, "sauvegarde": s["sha256"]}]),))
    return {"statut": "MIGREE" if vers > de else "REDESCENDUE", "de": de, "vers": vers, "objets": avant["p1c_objets"][0], "journal": avant["p1c_journal"][0], "contenu_identique": True}


def reporter_autorite(quittee: Magasin, restauree: Magasin, horloge) -> dict:
    """Avant toute reconnaissance : l'état restauré reprend les retraits plus récents de l'état quitté (organisation et mandats, inscriptions, porteurs, révocations, quotas, accords déjà donnés, refusés ou consommés).
    Seulement si l'état quitté est intègre et prolonge exactement la sauvegarde ; sinon rien n'est reporté, et cela se dit."""
    x = restauree.meta("restauration")
    if not x or x["etat"] != "A_RECONNAITRE":
        raise Refus("REPORT_HORS_RESTAURATION", 409)
    try:
        W.reperes(quittee)
        avant = W.reperes(restauree)
        with quittee.tx() as c:
            suite = all((c.execute("SELECT sha FROM p1c_journal WHERE org=? AND seq=?", (o, n)).fetchone() or [None])[0] == h for o, (n, h) in avant.items())
            orgs = [r[0] for r in c.execute("SELECT DISTINCT org FROM p1c_objets")]
            conf = [(r["emetteur"], r["revocations"]) for r in c.execute("SELECT * FROM p1c_confiance")]
    except (Refus, sqlite3.DatabaseError) as exc:
        return {"etat": "NON_ETABLI", "motif": "l'état quitté n'est pas lisible ou est altéré : " + (exc.code if isinstance(exc, Refus) else "BASE_ILLISIBLE"), "consequence": "les retraits postérieurs à la sauvegarde sont inconnus : à refaire par une personne avant de reconnaître"}
    if not suite:
        return {"etat": "NON_ETABLI", "motif": "l'état quitté ne prolonge pas la sauvegarde", "consequence": "les retraits postérieurs à la sauvegarde sont inconnus : à refaire par une personne avant de reconnaître"}
    faits = []
    for o in orgs:
        q, n = Espace(quittee, o, "operateur:local", horloge), Espace(restauree, o, "operateur:local", horloge)
        for g in ("quotas", "organisation", "client", "porteur", "temoin", "accueil", "progression", "demande"):
            for a in q.lister(g):
                b = n.trouver(g, a["ref"])
                if g == "demande" and b is None:                               # accord né après la sauvegarde : il porte sur une étape que l'état restauré n'a pas atteinte
                    continue
                if b is None or b["corps"] != a["corps"]:
                    r = n.ecrire(g, a["ref"], a["corps"], attendu=b["version"] if b else 0)
                    n.journaliser({"authentification": "OPERATEUR_LOCAL", "action": "restauration.reporter", "objet": g + ":" + a["ref"], "resultat": "REPORTE", "detail": r["sha"]})
                    faits.append(g)
    with restauree.tx() as c:
        for e, rev in conf:
            if rev:
                c.execute("UPDATE p1c_confiance SET revocations=? WHERE emetteur=?", (rev, e)), faits.append("revocations")
    return {"etat": "REPORTE", "par_genre": {g: faits.count(g) for g in sorted(set(faits))}}


def revenir(service, sauvegarde: str | Path, dossier: str | Path) -> dict:
    """Retour à un état sauvegardé, dans un dossier NEUF : l'état quitté reste en place, intact. Lecture seule jusqu'à la reconnaissance."""
    r = SB.restaurer(sauvegarde, dossier)
    m = Magasin(Path(dossier) / "service.db")
    rep = reporter_autorite(service.magasin, m, service.horloge)
    m.meta("restauration", {**m.meta("restauration"), "report_d_autorite": rep["etat"]})
    return {**r, "report_d_autorite": rep, "etat_quitte": "CONSERVE"}
