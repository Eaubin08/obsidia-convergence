# K1 : état au 29 décembre 2026

**Le Fondateur a restauré et rejoué K1 personnellement : PASS, finalité 5 sur 5, 172 lots sur 172, CONFORME.** Rien n'est à refaire.

| Constat | Origine |
|---|---|
| K1 PASS, 5/5, 172/172 | déclaration du Fondateur, 29/12/2026 |
| Reçu de finalité du 28/12/2026 (23 h 49 UTC) : K1 PASS, 5 cas réussis | `P1_FUNCTIONAL_02/RECU_K1_FINALITE.json`, inchangé |
| Module couvert `scripts/obsidia_governed_apply_v0.py` : empreinte `f6c102ac…32c93d` | vérifié ici, inchangé |
| Les sept fichiers absents de `C:\Users\User\ObsidiaP1Confiance` au moment du contrôle, 29/12/2026 vers midi | constaté ici par `k1-etat`, noms seulement |

Le rejeu n'a donc pas été observé par l'agent. Cela ne contredit pas la déclaration : les pièces ont pu être retirées après usage, ou le rejeu fait ailleurs. En conséquence, l'essai K1 de la suite échoue toujours sur ce poste, faute de pièces, et reste compté comme tel.

## Les sept fichiers

| Fichier | Nature |
|---|---|
| `KX108/kernel-hmac-v1.dpapi` | **sensible** : clé protégée, liée au compte Windows |
| `decisions/kxpre-….json` | technique : enregistrement PRE |
| `approval_request.json` | technique |
| `execution/approvals/…/approval.json` | technique : approbation |
| `execution/executions/…/execution.json` | technique |
| `candidate.patch` | technique |
| `selector/batches/…/batch_proposal.json` | technique |

Provenance : archive privée du Fondateur. Leurs empreintes ne sont pas données ici : les fichiers n'étaient pas sur ce poste et l'archive n'a pas été ouverte. La liste exacte des chemins est dans `P1_OPERATIONAL_01/04_PROCEDURE_RESTAURATION_FONDATEUR.md`.

## Ce qui n'a pas été fait

Aucune clé lue, copiée ou régénérée. Aucune demande PRE créée. Aucun mécanisme cryptographique modifié. K1 n'a pas été rejoué à la place du Fondateur.

## Si vous voulez une trace locale

Joindre la sortie de `python obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer`. C'est facultatif.
