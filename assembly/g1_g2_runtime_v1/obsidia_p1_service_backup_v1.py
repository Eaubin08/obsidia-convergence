"""P1-FUNCTIONAL-02 : sauvegarde bornée et restauration du service persistant.

Sauve l'état du SERVICE seulement (base et missions natives), jamais les dépôts ni les archives. Aucune clé n'y figure : la base ne contient que des clés
publiques et des défis hachés, les sessions vivent en mémoire. Une restauration réussie ne rend pas l'état légitime : le service restauré refuse toute
écriture jusqu'à sa reconnaissance, appuyée sur le témoin s'il existe.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
from pathlib import Path

import obsidia_p1_witness_registry_v1 as W
from obsidia_p1_service_store_v1 import Magasin, Refus, iso, sha

PLAFOND = 500_000_000
_SECRET = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY|OBSIDIA_KX108_SECRET_KEY\s*=|\bsk-[A-Za-z0-9]{20}|\bghp_[A-Za-z0-9]{30}")


def _h(f: Path) -> str:
    x = hashlib.sha256()
    with open(f, "rb") as g:
        while b := g.read(1 << 20):
            x.update(b)
    return x.hexdigest()


def sauvegarder(service, sortie: str | Path) -> dict:
    """Aucune écriture ne peut s'intercaler : la base est tenue pendant toute la copie. La mission en cours est sauvée « en cours » et sera récupérée par la voie native."""
    d, m = Path(sortie), service.magasin
    if d.exists():
        raise Refus("SAUVEGARDE_DEJA_PRESENTE", 409)
    natif = service.dossier / "natif"
    taille = m.chemin.stat().st_size + sum(f.stat().st_size for f in natif.rglob("*") if f.is_file())
    if taille > PLAFOND or shutil.disk_usage(d.parent if d.parent.exists() else service.dossier).free < 2 * taille + 1_000_000_000:
        raise Refus("SAUVEGARDE_TROP_GRANDE", 413, taille)
    tmp = d.with_name(d.name + ".partiel")
    if tmp.exists():
        raise Refus("SAUVEGARDE_PARTIELLE_PRESENTE", 409, tmp.name)
    tmp.mkdir(parents=True)
    rep = W.reperes(m)
    with m.tx() as verrou:
        lect, dst = sqlite3.connect(str(m.chemin)), sqlite3.connect(str(tmp / "service.db"))
        try:
            lect.backup(dst)
            if natif.is_dir():
                shutil.copytree(natif, tmp / "natif")
            avant = {o: verrou.execute("SELECT MAX(seq) FROM p1c_journal WHERE org=?", (o,)).fetchone()[0] for o in rep}
        finally:
            lect.close(), dst.close()
    if avant != {o: n for o, (n, _) in rep.items()}:                           # une entrée est arrivée juste avant la prise du verrou : la tête est relue dans la copie
        rep = W.reperes(Magasin(tmp / "service.db"))
    fichiers = {f.relative_to(tmp).as_posix(): [f.stat().st_size, _h(f)] for f in sorted(tmp.rglob("*")) if f.is_file()}
    if x := [n for n in fichiers if _SECRET.search((tmp / n).read_bytes())]:
        shutil.rmtree(tmp, True)
        raise Refus("SECRET_DETECTE", 409, len(x))
    n, t = W.tete(rep)
    corps = {"schema": "P1_SERVICE_BACKUP_V1", "a": iso(service.horloge()), "dossier_d_origine": sha(str(service.dossier.resolve())), "compteur": n, "tete": t, "reperes": rep, "fichiers": fichiers, "octets": sum(v[0] for v in fichiers.values())}
    (tmp / "MANIFESTE.json").write_text(json.dumps({**corps, "sha256": sha(corps)}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.rename(d)                                                             # une sauvegarde interrompue garde le nom « .partiel » : elle ne passe jamais pour complète
    return {"sauvegarde": d.name, "compteur": n, "tete": t, "fichiers": len(fichiers), "octets": corps["octets"], "sha256": sha(corps)}


def verifier(sauvegarde: str | Path) -> dict:
    """Intégrité : rien d'absent, rien d'ajouté, rien de changé ; puis la chaîne du journal et des objets relue dans la copie."""
    d = Path(sauvegarde)
    try:
        m = json.loads((d / "MANIFESTE.json").read_text(encoding="utf-8"))
        corps = {k: v for k, v in m.items() if k != "sha256"}
        if sha(corps) != m["sha256"] or d.name.endswith(".partiel"):
            raise Refus("MANIFESTE_ALTERE", 409)
    except (OSError, ValueError, KeyError) as exc:
        raise Refus("SAUVEGARDE_INCOMPLETE", 409, type(exc).__name__) from exc
    vus = {f.relative_to(d).as_posix(): f for f in d.rglob("*") if f.is_file() and f.name != "MANIFESTE.json"}
    if a := sorted(set(m["fichiers"]) - set(vus)):
        raise Refus("SAUVEGARDE_INCOMPLETE", 409, a[:5])
    if a := sorted(set(vus) - set(m["fichiers"])):
        raise Refus("SAUVEGARDE_AVEC_FICHIER_AJOUTE", 409, a[:5])
    if a := [n for n, v in m["fichiers"].items() if [vus[n].stat().st_size, _h(vus[n])] != v]:
        raise Refus("SAUVEGARDE_ALTEREE", 409, a[:5])
    return m


def restaurer(sauvegarde: str | Path, dossier: str | Path) -> dict:
    """Dans un dossier VIDE. Le service restauré se lit aussitôt et n'écrit rien avant `reconnaitre`."""
    m, d = verifier(sauvegarde), Path(dossier)
    if d.exists() and any(d.iterdir()):
        raise Refus("DOSSIER_NON_VIDE", 409)
    d.mkdir(parents=True, exist_ok=True)
    for n in m["fichiers"]:
        (d / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(sauvegarde) / n, d / n)
    mg = Magasin(d / "service.db")
    if W.tete(W.reperes(mg)) != (m["compteur"], m["tete"]):
        raise Refus("TETE_DIFFERENTE", 409)
    meme = sha(str(d.resolve())) == m["dossier_d_origine"]
    with mg.tx() as c:                                                        # baux et travailleurs appartiennent au processus disparu
        c.execute("DELETE FROM p1c_baux")
        c.execute("DELETE FROM p1c_travailleurs")
        c.execute("DELETE FROM p1c_defis")                                    # un défi sauvegardé en attente rendrait sa valeur à une ancienne réponse du témoin
    mg.meta("restauration", {"etat": "A_RECONNAITRE", "sauvegarde_du": m["a"], "sha256": m["sha256"], "compteur": m["compteur"], "meme_emplacement": meme})
    return {"etat": "A_RECONNAITRE", "compteur": m["compteur"], "sauvegarde_du": m["a"], "meme_emplacement": meme, "limite": None if meme else "autre emplacement : les arrêts humains des missions natives, liés à leur dépôt d'origine, ne se lèvent que si ce dépôt existe encore"}


def reconnaitre(service, *, par: str, declaration: dict | None = None, sans_temoin: str | None = None) -> dict:
    """Restauration technique → état courant reconnu. Un témoin reconnu qui a vu plus loin interdit la reconnaissance ; sans témoin, une personne l'assume et cela reste écrit."""
    x = service.magasin.meta("restauration")
    if not x or x["etat"] == "RECONNUE":
        raise Refus("RIEN_A_RECONNAITRE", 409)
    r = W.Registre(service.magasin, service.horloge, par)
    if r.actif():
        v = r.fraicheur(declaration)
        if not v["admissible"]:
            raise Refus("RESTAURATION_NON_RECONNUE:" + v["verdict"], 409, v["motif"])
        if not v["rejeu_exclu"]:                                              # une vieille déclaration, gardée avec la vieille sauvegarde, s'accorderait parfaitement avec elle
            raise Refus("RESTAURATION_NON_RECONNUE:REJEU_NON_EXCLU", 409, "porter un défi au témoin : `temoin demande --controle`, puis `attester`")
        base = {"verdict": v["verdict"], "legitimite": "CONFIRMEE_JUSQU_A_LA_DERNIERE_ANCRE"}
    elif sans_temoin:
        base = {"verdict": "SANS_TEMOIN", "legitimite": "DECLAREE_NON_DEMONTREE", "motif": str(sans_temoin)[:300], "temoins_ecartes": [o["ref"] for o in r.e.lister("temoin") if o["corps"]["ancres"]]}
    else:
        raise Refus("TEMOIN_OU_DECLARATION_REQUIS", 409)
    y = service.magasin.meta("restauration", {**x, "etat": "RECONNUE", "par": par, "a": iso(service.horloge()), **base})
    r._tracer("restauration.reconnaitre", x["sha256"][:32], base["verdict"])
    service.magasin.marquer()                                                  # la personne a reconnu CET état : la marque repart de lui
    return y
