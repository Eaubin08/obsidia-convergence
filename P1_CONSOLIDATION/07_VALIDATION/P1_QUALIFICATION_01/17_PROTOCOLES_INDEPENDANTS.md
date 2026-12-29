# Protocoles pour examinateurs extérieurs

**Aucun de ces protocoles n'a été exécuté par un tiers.** Les emplacements de nom, date et avis restent vides jusque-là.

Règles communes :
- l'examinateur n'a pas écrit ce code et choisit lui-même ses contre-épreuves ;
- il travaille sur une copie du commit candidat, avec des données fictives ;
- il ne reçoit ni clé, ni archive privée ;
- un échec est un résultat : il est noté, jamais corrigé pendant l'examen.

Préparation : Windows 11, Python 3.13, WSL2 avec Python 3, `unshare`, `setpriv` et `prlimit`. Vérifier d'abord les empreintes de `25_MANIFESTE_ET_REJEU.json`, puis lancer les commandes de sa rubrique `rejeu`.

## Q01 — Sécurité

| Étape | Attendu |
|---|---|
| Rejouer `test_p1_qualification01_security_v1.py` | tout réussit |
| Lire `obsidia_p1_client_service_v1.py`, `obsidia_p1_service_store_v1.py`, `client_routes.py` | constats écrits |
| Chercher à lire ou modifier une autre organisation | refus tracé |
| Chercher à faire avancer une mission après retrait d'un droit | arrêt avant l'étape suivante |
| Envoyer des entrées aléatoires à toutes les opérations | aucun effet sans trace, aucune erreur 500 |
| Analyser les dépendances listées dans `05_Q01_SECURITE.json` | liste des failles connues |

Points faibles déjà connus, à attaquer en premier : absence de TLS, plafond de 1 000 défis commun à tous, quota de sessions tenu par processus, journal hors quota de stockage.

## Q02 — Témoin C26

Suivre `18_PROTOCOLE_MACHINE_EXTERNE.md`.

## Q03 — Attestation C132

1. Le Fondateur choisit un vérificateur, puis reconnaît sa clé par un acte personnel.
2. Le vérificateur mesure lui-même, puis signe une attestation liée à une demande fraîche.
3. P1 la vérifie par ses contrôles natifs : émetteur reconnu, identité, révocation fraîche, portée, indépendance, provenance, nonce, admissibilité.
4. Contre-épreuves : attestation rejouée, périmée, d'une autre portée, d'un vérificateur non reconnu. Chacune doit donner HOLD.

Aucune condition ne se retire pour obtenir un résultat positif. Un ALLOW reste une décision de KX108.

## Q05 — Confinement

1. Rejouer `test_p1_qualification01_confinement_v1.py`.
2. Écrire des candidats qui cherchent à sortir. Le filtre d'appels système est une liste de refus : chercher ce qu'elle oublie.
3. Mesurer la mémoire totale prise par 64 processus.

**Attention :** ne pas sonder le canal `vsock` avec un ancien commit. Cela a probablement interrompu WSL pendant quatre minutes le 29/12/2026.

## Q06 — Continuité

Sur une machine dédiée : couper le courant pendant une mission, une sauvegarde, une migration et une écriture du témoin. Attendu : reprise possible, aucun résultat retenu deux fois, aucune autorité rendue.

## Q07 — Formel

1. Compiler `PREUVES/TEMOIN_ET_REVOCATION.lean` et relire ses hypothèses.
2. Recompiler `P1_METADATA_04/EPREUVE_F06/PHASES_ET_NATURES.lean`, puis comparer avec la sortie conservée.
3. Dire si chaque modèle décrit bien le programme. C'est le point le plus faible.

## Q09 — Contradiction

Pour chaque garantie de `13_Q09_DOSSIER_CONTRADICTOIRE.md` : confirmée, contestée ou non vérifiée, avec le motif.

| Protocole | Examinateur | Date | Avis |
|---|---|---|---|
| Q01 | | | |
| Q02 | | | |
| Q03 | | | |
| Q05 | | | |
| Q06 | | | |
| Q07 | | | |
| Q09 | | | |
