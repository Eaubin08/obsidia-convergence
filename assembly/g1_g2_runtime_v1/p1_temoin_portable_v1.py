"""Témoin externe portable de P1 (C26). Un seul fichier, à copier sur une AUTRE machine ; il n'importe rien de P1.

Il reçoit des têtes d'état, garde sa propre suite et signe ce qu'il a vu avec SA clé. Il ne voit aucun contenu, n'autorise rien, ne bloque rien.
Exige Python 3.10+ et `cryptography`. Aucun port n'est ouvert : les échanges sont des fichiers JSON.

  python p1_temoin_portable_v1.py initialiser --dossier D --id temoin:NOM     crée la clé ICI et affiche la fiche publique
  python p1_temoin_portable_v1.py recevoir    --dossier D --demande d.json --sortie r.json
  python p1_temoin_portable_v1.py derniere    --dossier D --sortie r.json     rend la dernière déclaration
  python p1_temoin_portable_v1.py attester    --dossier D --demande c.json --sortie r.json     la même, liée à un défi de P1 : prouve qu'elle est donnée maintenant
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA, DEMANDE = "P1_C26_MONOTONIC_WITNESS_V1", "P1_C26_WITNESS_REQUEST_V1"
DEFI, ATTESTATION = "P1_C26_FRESHNESS_CHALLENGE_V1", "P1_C26_FRESHNESS_ATTESTATION_V1"


def canon(v) -> bytes:
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def empreinte(v) -> str:
    return hashlib.sha256(canon(v)).hexdigest()


def poste() -> str:
    return hashlib.sha256(f"p1-poste|{platform.node()}|{platform.machine()}|{platform.system()}".encode()).hexdigest()


class RefusTemoin(Exception):
    pass


class Temoin:
    def __init__(self, dossier):
        self.d = Path(dossier)

    @classmethod
    def initialiser(cls, dossier, ident: str) -> "Temoin":
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        d = Path(dossier)
        if d.exists() and any(d.iterdir()):
            raise RefusTemoin("DOSSIER_NON_VIDE")
        if not re.fullmatch(r"temoin:[a-z0-9_.-]{1,60}", ident):
            raise RefusTemoin("IDENTIFIANT_INVALIDE")
        d.mkdir(parents=True, exist_ok=True)
        fd = os.open(d / "cle-privee", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Ed25519PrivateKey.generate().private_bytes_raw())
        t = cls(d)
        t._ecrire({"witness_id": ident, "suite": []})
        return t

    def _cle(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes((self.d / "cle-privee").read_bytes())

    @contextmanager
    def _seul(self):
        """Un seul processus lit puis signe à la fois : sans cela, deux demandes simultanées feraient signer deux histoires sous le même numéro. Le système rend le verrou si le processus meurt."""
        with open(self.d / "verrou", "a+b") as f:
            if os.name == "nt":
                import msvcrt
                import time
                while True:
                    try:
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                        break
                    except OSError:
                        time.sleep(0.02)
                try:
                    yield
                finally:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX)
                yield

    def _ecrire(self, e: dict) -> None:
        tmp = self.d / "etat.tmp"
        with open(tmp, "wb") as f:
            f.write(canon(e))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.d / "etat.json")

    def _lire(self) -> dict:
        """Relit toute la suite : une entrée retirée ou changée rend le témoin inutilisable plutôt que complaisant."""
        e, prec, pub = json.loads((self.d / "etat.json").read_text(encoding="utf-8")), None, self._cle().public_key()
        for x in e["suite"]:
            try:
                pub.verify(base64.b64decode(x["declaration"]["signature_b64"]), canon({k: v for k, v in x["declaration"].items() if k != "signature_b64"}))
            except Exception as exc:
                raise RefusTemoin("ETAT_DU_TEMOIN_ALTERE") from exc
            if x["precedent"] != prec:
                raise RefusTemoin("ETAT_DU_TEMOIN_ALTERE")
            prec = empreinte(x)
        return e

    def fiche(self) -> dict:
        """Ce que l'exploitant remet au Fondateur. Aucune donnée secrète."""
        return {"witness_id": self._lire()["witness_id"], "cle_publique_b64": base64.b64encode(self._cle().public_key().public_bytes_raw()).decode(), "poste": poste()}

    def recevoir(self, demande: dict) -> dict:
        if not isinstance(demande, dict) or set(demande) != {"schema", "counter", "state_head_sha256", "precedent"} or demande["schema"] != DEMANDE or type(demande["counter"]) is not int or demande["counter"] < 0 or not re.fullmatch(r"[0-9a-f]{64}", str(demande["state_head_sha256"])):
            raise RefusTemoin("DEMANDE_ILLISIBLE")
        with self._seul():
            return self._signer(demande)

    def _signer(self, demande: dict) -> dict:
        e = self._lire()
        d = e["suite"][-1]["declaration"] if e["suite"] else None
        if d and demande["counter"] < d["counter"]:
            raise RefusTemoin("RETOUR_EN_ARRIERE")
        if d and demande["counter"] == d["counter"]:
            if demande["state_head_sha256"] == d["state_head_sha256"]:
                return d                                                      # même demande rejouée : même réponse, rien de neuf
            raise RefusTemoin("HISTORIQUE_DIVERGENT")
        attendu = {"counter": d["counter"], "state_head_sha256": d["state_head_sha256"]} if d else None
        if d and demande["precedent"] != attendu:
            raise RefusTemoin("CONTINUITE_ROMPUE")
        corps = {"schema": SCHEMA, "witness_id": e["witness_id"], "counter": demande["counter"], "state_head_sha256": demande["state_head_sha256"], "issued_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        r = {**corps, "signature_b64": base64.b64encode(self._cle().sign(canon(corps))).decode()}
        e["suite"].append({"declaration": r, "repris_de": demande["precedent"] if not d else None, "precedent": empreinte(e["suite"][-1]) if e["suite"] else None})
        self._ecrire(e)
        return r

    def derniere(self) -> dict:
        e = self._lire()
        if not e["suite"]:
            raise RefusTemoin("AUCUN_ETAT_RECU")
        return e["suite"][-1]["declaration"]

    def attester(self, defi: dict) -> dict:
        """La dernière déclaration, signée avec le défi tiré par P1 : une ancienne réponse rejouée ne le porte pas."""
        if not isinstance(defi, dict) or set(defi) != {"schema", "defi"} or defi["schema"] != DEFI or not re.fullmatch(r"[0-9a-f]{64}", str(defi["defi"])):
            raise RefusTemoin("DEFI_ILLISIBLE")
        corps = {"schema": ATTESTATION, "defi": defi["defi"], "declaration": self.derniere(), "attestee_a": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        return {**corps, "signature_b64": base64.b64encode(self._cle().sign(canon(corps))).decode()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["initialiser", "fiche", "recevoir", "derniere", "attester"])
    ap.add_argument("--dossier", required=True), ap.add_argument("--id"), ap.add_argument("--demande"), ap.add_argument("--sortie")
    a = ap.parse_args()
    try:
        t = Temoin.initialiser(a.dossier, a.id or "") if a.action == "initialiser" else Temoin(a.dossier)
        r = (t.recevoir if a.action == "recevoir" else t.attester)(json.loads(Path(a.demande or "").read_text(encoding="utf-8"))) if a.action in ("recevoir", "attester") else t.derniere() if a.action == "derniere" else t.fiche()
    except (RefusTemoin, OSError, ValueError) as exc:
        print(f"Refus : {exc}")
        return 2
    texte = json.dumps(r, ensure_ascii=False, indent=1)
    Path(a.sortie).write_text(texte + "\n", encoding="utf-8") if a.sortie else print(texte)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
