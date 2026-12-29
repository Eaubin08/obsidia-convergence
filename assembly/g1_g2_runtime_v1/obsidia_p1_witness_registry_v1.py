"""P1-FUNCTIONAL-02 : côté P1 du témoin externe (C26). Déclarer, reconnaître, ancrer, vérifier, révoquer, remplacer.

Réutilise le contrat existant : `verify_witness` et `freshness` (zone `ancrage`). Aucune seconde architecture cryptographique.
Machine, identité, rôle, capacité, autorisation et indépendance sont six choses différentes ; un témoin sur CE poste n'est jamais indépendant.
Un autre poste n'est qu'une déclaration : C26 n'est qualifiée qu'après un essai réel mené ailleurs.
"""
from __future__ import annotations

import base64
import secrets

from obsidia_p1_resource_holders_v1 import poste
from obsidia_p1_service_store_v1 import Espace, Magasin, Refus, canon, iso, sha

ESPACE = "poste:local"
DEMANDE = "P1_C26_WITNESS_REQUEST_V1"
DEFI, ATTESTATION, DEFI_JOURS = "P1_C26_FRESHNESS_CHALLENGE_V1", "P1_C26_FRESHNESS_ATTESTATION_V1", 7      # le défi peut voyager sur une clé USB
ETATS = ("DECLARE", "RECONNU", "RETIRE", "REMPLACE", "REVOQUE")


def _F():
    from scripts import obsidia_p1_functions_cli_v1 as F
    return F


def reperes(m: Magasin) -> dict[str, list]:
    """Dernière entrée du journal de chaque organisation, chaîne entière revérifiée."""
    from datetime import datetime, timezone
    out = {}
    with m.tx() as c:
        orgs = [r[0] for r in c.execute("SELECT DISTINCT org FROM p1c_journal WHERE org NOT LIKE 'poste:%' ORDER BY org")]
    for o in orgs:
        j = Espace(m, o, "temoin", lambda: datetime.now(timezone.utc)).journal()
        out[o] = [j[-1]["seq"], j[-1]["sha"]]
    return out


def tete(rep: dict[str, list]) -> tuple[int, str]:
    """(compteur, empreinte) : seul ce couple part vers le témoin. Ni nom d'organisation, ni contenu."""
    return sum(n for n, _ in rep.values()), sha([[o, *v] for o, v in sorted(rep.items())])


class Registre:
    def __init__(self, magasin: Magasin, horloge, par: str = "operateur:local"):
        self.m, self.e, self.h = magasin, Espace(magasin, ESPACE, par, horloge), horloge

    def _tracer(self, action, objet, resultat):
        self.e.journaliser({"authentification": "OPERATEUR_LOCAL", "action": "temoin." + action, "objet": objet, "resultat": resultat})

    def declarer(self, fiche: dict, *, role: str = "TEMOIN_MONOTONE") -> dict:
        try:
            ok = set(fiche) == {"witness_id", "cle_publique_b64", "poste"} and len(base64.b64decode(fiche["cle_publique_b64"], validate=True)) == 32 and fiche["witness_id"].startswith("temoin:")
        except (ValueError, TypeError, AttributeError):
            ok = False
        if not ok:
            raise Refus("FICHE_ILLISIBLE", 400)
        if self.e.trouver("temoin", fiche["witness_id"]):
            raise Refus("TEMOIN_DEJA_DECLARE", 409)
        r = self.e.ecrire("temoin", fiche["witness_id"], {**fiche, "role": role, "etat": "DECLARE", "ancres": [], "succede_a": None}, attendu=0)
        self._tracer("declarer", fiche["witness_id"], "DECLARE")
        return self._vue(r)

    def _vue(self, o) -> dict:
        c = o["corps"]
        return {"temoin": o["ref"], "etat": c["etat"], "role": c["role"], "ancres": len(c["ancres"]), "compteur": c["ancres"][-1]["counter"] if c["ancres"] else None, "independance": "AUCUNE_MEME_POSTE" if c["poste"] == poste() else "DECLAREE_NON_DEMONTREE", "c26_qualifiee": False, "autorite": "NONE"}

    def _changer(self, o, action, **v):
        r = self.e.ecrire("temoin", o["ref"], {**o["corps"], **v}, attendu=o["version"])
        self._tracer(action, o["ref"], r["corps"]["etat"])
        return self._vue(r)

    def reconnaitre(self, ident: str) -> dict:
        """Acte de la personne qui répond de l'installation. La clé reconnue est celle de la fiche ; changer de clé, c'est changer de témoin."""
        o = self.e.lire("temoin", ident)
        if o["corps"]["etat"] != "DECLARE":
            raise Refus("TEMOIN_" + o["corps"]["etat"], 409)
        if self.actif():
            raise Refus("TEMOIN_DEJA_ACTIF", 409, "utiliser le remplacement")
        return self._changer(o, "reconnaitre", etat="RECONNU")

    def actif(self) -> dict | None:
        return next((o for o in self.e.lister("temoin") if o["corps"]["etat"] == "RECONNU"), None)

    def revoquer(self, ident: str, *, etat: str = "REVOQUE") -> dict:
        o = self.e.lire("temoin", ident)
        if o["corps"]["etat"] not in ("DECLARE", "RECONNU") or etat not in ("REVOQUE", "RETIRE"):
            raise Refus("TEMOIN_" + o["corps"]["etat"], 409)
        return self._changer(o, "revoquer", etat=etat)

    def _derniere(self) -> dict | None:
        xs = [a for o in self.e.lister("temoin") for a in o["corps"]["ancres"]]
        return max(xs, key=lambda a: a["counter"], default=None)

    def demande(self) -> dict:
        """Ce qui part vers le témoin."""
        n, t = tete(reperes(self.m))
        d = self._derniere()
        return {"schema": DEMANDE, "counter": n, "state_head_sha256": t, "precedent": {k: d[k] for k in ("counter", "state_head_sha256")} if d else None}

    def _signataire(self, decl: dict) -> dict:
        o = self.e.trouver("temoin", str(decl.get("witness_id"))) if isinstance(decl, dict) else None
        if o is None:
            raise Refus("TEMOIN_INCONNU", 403)
        if o["corps"]["etat"] != "RECONNU":
            raise Refus("TEMOIN_" + o["corps"]["etat"], 403)
        return o

    def _tete_a(self, rep: dict) -> str | None:
        """La tête qu'aurait aujourd'hui l'historique AUX MÊMES positions : fausse dès qu'une entrée passée a changé ou disparu."""
        with self.m.tx() as c:
            v = {o: [n, (c.execute("SELECT sha FROM p1c_journal WHERE org=? AND seq=?", (o, n)).fetchone() or [None])[0]] for o, (n, _) in rep.items()}
        return tete(v)[1]

    def enregistrer(self, decl: dict, envoyee: dict) -> dict:
        """La réponse du témoin devient une ancre : signature, tête liée, compteur strictement croissant au-delà de TOUS les témoins passés."""
        o, d = self._signataire(decl), self._derniere()
        rep = reperes(self.m)
        n, t = tete(rep)
        ok, why = _F().verify_witness(decl, public_key_b64=o["corps"]["cle_publique_b64"], state_head_sha256=envoyee["state_head_sha256"], high_water_mark=d["counter"] if d else -1)
        if not ok or decl["counter"] != envoyee["counter"]:
            self._tracer("enregistrer", o["ref"], "REFUS:" + (why if not ok else "COMPTEUR_DIFFERENT"))
            raise Refus("ANCRE_REFUSEE:" + (why.split("(")[0] if not ok else "COMPTEUR_DIFFERENT"), 409, why)
        if (n, t) != (envoyee["counter"], envoyee["state_head_sha256"]):
            raise Refus("ETAT_CHANGE_DEPUIS_LA_DEMANDE", 409, "refaire une demande")
        return self._changer(o, "enregistrer", ancres=[*o["corps"]["ancres"], {"counter": n, "state_head_sha256": t, "reperes": rep, "a": iso(self.h()), "declaration": decl}])

    def defi(self) -> dict:
        """À porter au témoin (`attester`). Usage unique."""
        d = secrets.token_hex(32)
        self.m.emettre_defi("temoin:" + d, self.h().timestamp(), duree=DEFI_JOURS * 86400)
        return {"schema": DEFI, "defi": d}

    def _attestation(self, a: dict, cle: str) -> str | None:
        """None : signée par ce témoin, pour un défi émis ici, jamais présenté, encore valable."""
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            if set(a) != {"schema", "defi", "declaration", "attestee_a", "signature_b64"}:
                return "INDETERMINE"
            Ed25519PublicKey.from_public_bytes(base64.b64decode(cle)).verify(base64.b64decode(a["signature_b64"]), canon({k: v for k, v in a.items() if k != "signature_b64"}).encode())
            self.m.consommer_defi("temoin:" + a["defi"], self.h().timestamp())
        except Refus:
            return "REJEU_NON_EXCLU"
        except (InvalidSignature, ValueError, TypeError):
            return "INDETERMINE"
        return None

    def fraicheur(self, decl: dict | None) -> dict:
        """État local confronté à la dernière déclaration du témoin. Témoin muet : INCONNU, jamais « cohérent ».
        Une déclaration nue peut être ancienne et rejouée ; seule une attestation liée à un défi (`defi`) l'exclut."""
        if decl is None:
            return {"verdict": "INCONNU", "motif": "témoin injoignable", "admissible": False}
        att = decl if isinstance(decl, dict) and decl.get("schema") == ATTESTATION else None
        decl = att.get("declaration") if att else decl
        o = self._signataire(decl)
        if att and (x := self._attestation(att, o["corps"]["cle_publique_b64"])):
            return {"verdict": x, "motif": "défi inconnu, périmé ou déjà présenté" if x == "REJEU_NON_EXCLU" else "attestation illisible ou signature fausse", "admissible": False, "rejeu_exclu": False, "independance": self._vue(o)["independance"]}
        n, t = tete(reperes(self.m))
        v, why = _F().freshness(decl, public_key_b64=o["corps"]["cle_publique_b64"], local_head=t, local_hwm=n)
        if v == "TEMOIN_EN_RETARD":                                          # l'état local est plus avancé : contient-il bien ce que le témoin a vu ?
            a = next((a for a in o["corps"]["ancres"] if a["counter"] == decl["counter"] and a["state_head_sha256"] == decl["state_head_sha256"]), None)
            if a is None:
                v, why = "INDETERMINE", "le témoin a vu un état que ce poste n'a pas enregistré"
            elif self._tete_a(a["reperes"]) != a["state_head_sha256"]:
                v, why = "FORK_SUSPECT", "l'historique déjà attesté a changé"
            else:
                v, why = "CONTINU", f"tout ce que le témoin a vu est encore là ; {n - decl['counter']} entrée(s) plus récentes, non attestées"
        d = o["corps"]["ancres"][-1] if o["corps"]["ancres"] else None
        if v in ("A_JOUR", "CONTINU") and d and decl["counter"] < d["counter"]:   # ce poste détient une déclaration plus récente du même témoin
            v, why = "TEMOIN_EN_RECUL", f"le témoin s'arrête à {decl['counter']} alors qu'il avait déjà signé {d['counter']} : réponse ancienne, ou témoin restauré"
        return {"verdict": v, "motif": why, "admissible": v in ("A_JOUR", "CONTINU"), "rejeu_exclu": att is not None, "independance": self._vue(o)["independance"]}

    def remplacer(self, ancien: str, nouveau: str, decl: dict | None) -> dict:
        """Le nouveau reprend APRÈS le compteur de l'ancien. Dernière déclaration de l'ancien exigée ; perdu, le remplacement est possible mais la rupture reste écrite."""
        a, n = self.e.lire("temoin", ancien), self.e.lire("temoin", nouveau)
        if a["corps"]["etat"] not in ("RECONNU", "REVOQUE") or n["corps"]["etat"] != "DECLARE":
            raise Refus("REMPLACEMENT_REFUSE", 409, {"ancien": a["corps"]["etat"], "nouveau": n["corps"]["etat"]})
        if a["corps"]["cle_publique_b64"] == n["corps"]["cle_publique_b64"]:
            raise Refus("MEME_CLE", 409)
        continu = False
        if decl is not None and a["corps"]["etat"] == "RECONNU":
            f = self.fraicheur(decl)
            if not f["admissible"]:
                raise Refus("REMPLACEMENT_REFUSE", 409, f)
            continu = True
        if a["corps"]["etat"] == "RECONNU":
            self._changer(a, "remplacer", etat="REMPLACE")
        return {**self._changer(n, "remplacer", etat="RECONNU", succede_a={"temoin": ancien, "continuite": "DEMONTREE" if continu else "ROMPUE_ET_DECLAREE", "a_partir_de": (self._derniere() or {}).get("counter")}), "continuite": "DEMONTREE" if continu else "ROMPUE_ET_DECLAREE"}

    def etat(self) -> dict:
        return {"temoins": [self._vue(o) for o in self.e.lister("temoin")], "derniere_ancre": (self._derniere() or {}).get("a"), "c26_qualifiee": False, "motif": "un essai réel sur une machine indépendante reste nécessaire"}
