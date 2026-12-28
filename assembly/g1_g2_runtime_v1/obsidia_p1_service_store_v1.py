"""P1-FUNCTIONAL-01 : magasin persistant du service client (SQLite, tables `p1c_*`).

NON SOUVERAIN. Objets versionnés jamais réécrits, journal chaîné, quotas, défis à usage unique. Toute lecture ou écriture d'objet passe par `Espace`,
lié à UNE organisation : aucune requête n'accepte l'organisation en paramètre libre. La chaîne d'empreintes détecte une altération partielle ; elle ne
protège pas contre quelqu'un qui réécrirait tout le fichier (témoin externe : lot F4).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

QUOTAS_DEFAUT = {"requetes_par_minute": 120, "objets": 5000, "octets": 50_000_000, "octets_par_objet": 4_000_000, "missions_ouvertes": 10, "sessions": 5, "executions_par_heure": 200}
_SCHEMA = """
CREATE TABLE IF NOT EXISTS p1c_objets(org TEXT NOT NULL, genre TEXT NOT NULL, ref TEXT NOT NULL, version INTEGER NOT NULL, corps TEXT NOT NULL, auteur TEXT NOT NULL, a TEXT NOT NULL, precedent TEXT, sha TEXT NOT NULL, PRIMARY KEY(org,genre,ref,version));
CREATE TABLE IF NOT EXISTS p1c_journal(org TEXT NOT NULL, seq INTEGER NOT NULL, corps TEXT NOT NULL, precedent TEXT, sha TEXT NOT NULL, PRIMARY KEY(org,seq));
CREATE TABLE IF NOT EXISTS p1c_defis(sha TEXT PRIMARY KEY, expire REAL NOT NULL, consomme INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS p1c_usage(org TEXT NOT NULL, mesure TEXT NOT NULL, fenetre INTEGER NOT NULL, n INTEGER NOT NULL, PRIMARY KEY(org,mesure,fenetre));
CREATE TABLE IF NOT EXISTS p1c_confiance(emetteur TEXT PRIMARY KEY, contexte TEXT NOT NULL, revocations TEXT);
""" + "".join(f"CREATE TRIGGER IF NOT EXISTS {t}_{g} BEFORE {g} ON {t} BEGIN SELECT RAISE(ABORT,'HISTORIQUE_IMMUABLE'); END;" for t in ("p1c_objets", "p1c_journal") for g in ("UPDATE", "DELETE"))


class Refus(Exception):
    """Refus attendu : code stable, statut HTTP équivalent, détail sans donnée d'une autre organisation."""

    def __init__(self, code: str, http: int = 409, detail: Any = None):
        super().__init__(code)
        self.code, self.http, self.detail = code, http, detail


def canon(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(v: Any) -> str:
    return hashlib.sha256((v if isinstance(v, str) else canon(v)).encode("utf-8")).hexdigest()


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Magasin:
    def __init__(self, chemin: str | Path):
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        con = self._ouvrir()
        try:
            con.executescript(_SCHEMA)
        finally:
            con.close()

    def _ouvrir(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.chemin), timeout=30, isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    @contextmanager
    def tx(self):
        """Transaction exclusive : lecture puis écriture sans qu'un autre processus s'intercale."""
        con = self._ouvrir()
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
            except BaseException:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")
        finally:
            con.close()

    # ── défis : émis par le service, consommés une seule fois, y compris après redémarrage ──
    def emettre_defi(self, defi: str, maintenant: float, duree: int = 120, plafond: int = 1000) -> None:
        with self.tx() as c:
            c.execute("DELETE FROM p1c_defis WHERE expire<?", (maintenant - 3600,))
            if c.execute("SELECT COUNT(*) FROM p1c_defis WHERE consomme=0 AND expire>=?", (maintenant,)).fetchone()[0] >= plafond:
                raise Refus("TROP_DE_DEFIS_EN_ATTENTE", 429)
            c.execute("INSERT INTO p1c_defis VALUES(?,?,0)", (sha(defi), maintenant + duree))

    def consommer_defi(self, defi: str, maintenant: float) -> None:
        with self.tx() as c:
            if c.execute("UPDATE p1c_defis SET consomme=1 WHERE sha=? AND consomme=0 AND expire>?", (sha(defi), maintenant)).rowcount != 1:
                raise Refus("DEFI_INCONNU_PERIME_OU_DEJA_UTILISE", 401)

    # ── confiance ──
    def confiance(self, emetteur: str) -> tuple[dict, dict | None] | None:
        with self.tx() as c:
            r = c.execute("SELECT contexte,revocations FROM p1c_confiance WHERE emetteur=?", (emetteur,)).fetchone()
        return (json.loads(r[0]), json.loads(r[1]) if r[1] else None) if r else None

    def enregistrer_confiance(self, contexte: dict) -> None:
        with self.tx() as c:
            r = c.execute("SELECT contexte FROM p1c_confiance WHERE emetteur=?", (contexte["issuer_ref"],)).fetchone()
            if r and json.loads(r[0]) != contexte:
                raise Refus("EMETTEUR_DEJA_LIE_A_UNE_AUTRE_CLE")
            c.execute("INSERT OR IGNORE INTO p1c_confiance VALUES(?,?,NULL)", (contexte["issuer_ref"], canon(contexte)))

    def enregistrer_revocations(self, liste: dict) -> None:
        with self.tx() as c:
            r = c.execute("SELECT revocations FROM p1c_confiance WHERE emetteur=?", (liste["issuer_ref"],)).fetchone()
            if r is None:
                raise Refus("EMETTEUR_INCONNU", 404)
            if r[0]:
                a = json.loads(r[0])
                if liste["issued_utc"] < a["issued_utc"] or not set(a["revoked_principal_refs"]) <= set(liste["revoked_principal_refs"]):
                    raise Refus("LISTE_DE_REVOCATION_EN_RECUL")               # une révocation ne s'efface pas en rejouant une liste plus ancienne
            c.execute("UPDATE p1c_confiance SET revocations=? WHERE emetteur=?", (canon(liste), liste["issuer_ref"]))


class Espace:
    """Accès aux données d'UNE organisation. C'est le seul chemin vers les objets."""

    def __init__(self, magasin: Magasin, org: str, auteur: str, horloge):
        self._m, self.__org, self.auteur, self._h = magasin, org, auteur, horloge

    @property
    def org(self) -> str:
        return self.__org

    def _ligne(self, r) -> dict:
        x = {"org": self.org, "genre": r["genre"], "ref": r["ref"], "version": r["version"], "corps": json.loads(r["corps"]), "auteur": r["auteur"], "a": r["a"], "precedent": r["precedent"]}
        if sha(x) != r["sha"]:
            raise Refus("OBJET_ALTERE", 409, {"genre": r["genre"], "ref": r["ref"], "version": r["version"]})
        return {**x, "sha": r["sha"]}

    def trouver(self, genre: str, ref: str, version: int | None = None) -> dict | None:
        with self._m.tx() as c:
            r = c.execute("SELECT * FROM p1c_objets WHERE org=? AND genre=? AND ref=? AND version=COALESCE(?,(SELECT MAX(version) FROM p1c_objets WHERE org=? AND genre=? AND ref=?))", (self.org, genre, ref, version, self.org, genre, ref)).fetchone()
        return self._ligne(r) if r else None

    def lire(self, genre: str, ref: str, version: int | None = None) -> dict:
        r = self.trouver(genre, ref, version)
        if r is None:                                                         # même réponse que l'objet n'existe nulle part ou appartienne à une autre organisation
            raise Refus("OBJET_INCONNU", 404, {"genre": genre, "ref": ref})
        return r

    def lister(self, genre: str) -> list[dict]:
        with self._m.tx() as c:
            rs = c.execute("SELECT o.* FROM p1c_objets o JOIN (SELECT ref r,MAX(version) v FROM p1c_objets WHERE org=? AND genre=? GROUP BY ref) d ON o.ref=d.r AND o.version=d.v WHERE o.org=? AND o.genre=? ORDER BY o.ref", (self.org, genre, self.org, genre)).fetchall()
        return [self._ligne(r) for r in rs]

    def versions(self, genre: str, ref: str) -> list[dict]:
        with self._m.tx() as c:
            rs = c.execute("SELECT * FROM p1c_objets WHERE org=? AND genre=? AND ref=? ORDER BY version", (self.org, genre, ref)).fetchall()
        xs = [self._ligne(r) for r in rs]
        for i, x in enumerate(xs):
            if x["version"] != i + 1 or x["precedent"] != (xs[i - 1]["sha"] if i else None):
                raise Refus("HISTORIQUE_ROMPU", 409, {"genre": genre, "ref": ref})
        return xs

    def quotas(self) -> dict:
        r = self.trouver("quotas", "quotas")
        return {**QUOTAS_DEFAUT, **(r["corps"] if r else {})}

    def ecrire(self, genre: str, ref: str, corps: dict, *, attendu: int) -> dict:
        """`attendu` : version sur laquelle l'auteur s'est fondé (0 pour une création). Une écriture concurrente est refusée, jamais écrasée."""
        q, texte = self.quotas(), canon(corps)
        if len(texte.encode()) > q["octets_par_objet"]:
            raise Refus("QUOTA_DEPASSE:octets_par_objet", 413)
        with self._m.tx() as c:
            r = c.execute("SELECT version,sha FROM p1c_objets WHERE org=? AND genre=? AND ref=? ORDER BY version DESC LIMIT 1", (self.org, genre, ref)).fetchone()
            if (r["version"] if r else 0) != attendu:
                raise Refus("CONFLIT_DE_VERSION", 409, {"attendue": attendu, "presente": r["version"] if r else 0})
            n, o = c.execute("SELECT COUNT(*),COALESCE(SUM(LENGTH(CAST(corps AS BLOB))),0) FROM p1c_objets WHERE org=?", (self.org,)).fetchone()
            if genre != "quotas" and (n >= q["objets"] or o + len(texte.encode()) > q["octets"]):
                raise Refus("QUOTA_DEPASSE:" + ("objets" if n >= q["objets"] else "octets"), 429)
            x = {"org": self.org, "genre": genre, "ref": ref, "version": attendu + 1, "corps": json.loads(texte), "auteur": self.auteur, "a": iso(self._h()), "precedent": r["sha"] if r else None}
            c.execute("INSERT INTO p1c_objets VALUES(?,?,?,?,?,?,?,?,?)", (self.org, genre, ref, attendu + 1, texte, self.auteur, x["a"], x["precedent"], sha(x)))
        return {**x, "sha": sha(x)}

    def exiger_marge(self, objets: int, octets: int) -> None:
        """Avant de prendre une étape : la place doit exister pour en écrire le résultat, sinon la mission resterait prise."""
        q = self.quotas()
        with self._m.tx() as c:
            n, o = c.execute("SELECT COUNT(*),COALESCE(SUM(LENGTH(CAST(corps AS BLOB))),0) FROM p1c_objets WHERE org=?", (self.org,)).fetchone()
        if n + objets > q["objets"] or o + octets > q["octets"]:
            raise Refus("QUOTA_DEPASSE:" + ("objets" if n + objets > q["objets"] else "octets"), 429)

    def compter(self, mesure: str, fenetre_s: int, limite: int) -> int:
        """Compteur persistant et partagé par tous les acteurs, sessions et processus de l'organisation."""
        f = int(self._h().timestamp()) // fenetre_s
        with self._m.tx() as c:
            c.execute("DELETE FROM p1c_usage WHERE org=? AND mesure=? AND fenetre<?", (self.org, mesure, f - 1))
            c.execute("INSERT INTO p1c_usage VALUES(?,?,?,1) ON CONFLICT(org,mesure,fenetre) DO UPDATE SET n=n+1", (self.org, mesure, f))
            n = c.execute("SELECT n FROM p1c_usage WHERE org=? AND mesure=? AND fenetre=?", (self.org, mesure, f)).fetchone()[0]
        if n > limite:
            raise Refus("QUOTA_DEPASSE:" + mesure, 429)
        return n

    def journaliser(self, entree: dict) -> str:
        with self._m.tx() as c:
            r = c.execute("SELECT seq,sha FROM p1c_journal WHERE org=? ORDER BY seq DESC LIMIT 1", (self.org,)).fetchone()
            seq, prec = (r["seq"] + 1, r["sha"]) if r else (1, None)
            corps = {"a": iso(self._h()), "acteur": self.auteur, **entree}
            h = sha({"org": self.org, "seq": seq, "corps": corps, "precedent": prec})
            c.execute("INSERT INTO p1c_journal VALUES(?,?,?,?,?)", (self.org, seq, canon(corps), prec, h))
        return h

    def journal(self) -> list[dict]:
        """Relit et vérifie toute la chaîne ; une entrée modifiée, retirée ou déplacée est un refus."""
        with self._m.tx() as c:
            rs = c.execute("SELECT * FROM p1c_journal WHERE org=? ORDER BY seq", (self.org,)).fetchall()
        out, prec = [], None
        for i, r in enumerate(rs, 1):
            corps = json.loads(r["corps"])
            if r["seq"] != i or r["precedent"] != prec or r["sha"] != sha({"org": self.org, "seq": i, "corps": corps, "precedent": prec}):
                raise Refus("JOURNAL_ALTERE", 409, {"seq": r["seq"]})
            prec = r["sha"]
            out.append({"seq": i, **corps, "sha": prec})
        return out
