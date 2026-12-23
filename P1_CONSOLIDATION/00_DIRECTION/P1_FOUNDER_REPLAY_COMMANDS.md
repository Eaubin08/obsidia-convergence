# Qualification fondatrice K1 — procédure simple

> **ÉTAT AU 24/12/2026 : QUALIFICATION K1 RÉUSSIE.** Exécutée personnellement par le Fondateur sur sa machine réelle, clé locale protégée par DPAPI : `1 passed in 0.61s`. Provenance, portée et limites : `apps/p1_governance_console/reference/P1_FOUNDER_QUALIFICATIONS_V1.json`. Cette procédure reste valable pour la rejouer ; l'assistant ne la lance jamais. Elle établit l'authenticité cryptographique LOCALE de l'enregistrement PRE : elle n'est ni une attestation externe de l'identité civile, ni une ratification constitutionnelle.


**Objectif.** Vérifier, avec VOTRE clé locale, que l'enregistrement de décision « PRE » conservé sur votre machine est authentique et reste bien en HOLD, et que l'approbation de build qui lui est liée est valide. C'est le seul test que l'assistant ne peut pas faire : il faut votre clé.

## 1. Avant de lancer (aucune clé touchée)
```
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-etat
```
Cette commande ne regarde que l'**existence** de 4 éléments (la clé protégée DPAPI, votre magasin PRE, l'enregistrement `kxpre-37ca3e8f…`, la demande d'approbation). Elle ne lit pas la clé. Sur ce poste, les 4 sont présents (constaté le 23/12/2026).

## 2. Ce que fait `k1-rejouer --confirmer` (lu dans le code, pas supposé)
Elle lance UN test : `test_current_pre_status_revalidates_the_persisted_hold_and_build_approval`.
| | Détail |
|---|---|
| **Lit** | les enregistrements de décision de `%LOCALAPPDATA%\Obsidia\kx108_decisions` et de `…\p1_native_pre\2cc400…\decisions` ; `approval.json` ; `approval_request.json` ; le dossier `execution` ; le patch candidat désigné par la demande ; **votre clé K1** (fichier DPAPI `Obsidia\KX108\kernel-hmac-v1.dpapi`) |
| **Vérifie** | structure de l'enregistrement ; **authenticité (HMAC avec votre clé)** ; porte = HOLD ; l'approbation correspond au même lot, à la même autorité d'exécution et au même identifiant ; l'approbation est « revalidée » ; **aucune signature humaine cryptographique n'est présente** (c'est attendu) |
| **Modifie** | **rien sur le disque.** Les fonctions appelées ne font aucune écriture (contrôlé dans le code) ; l'ancien délai d'expiration de la demande est volontairement ignoré (aucune approbation n'est renouvelée) |
| **Clé** | déchiffrée par Windows **en mémoire** le temps du test ; jamais écrite, copiée, affichée ni envoyée ; la CLI n'imprime que les 6 dernières lignes de sortie du test |
| **Réseau** | aucun appel |
| **Autorité** | aucune : ni ticket, ni signature, ni levée de HOLD |

## 3. Pour la lancer (vous seul)
```
! python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer
```
Sans `--confirmer`, la commande refuse.

## 4. Lire le résultat
- **« RÉUSSIE »** : l'enregistrement est authentique avec votre clé, il est en HOLD, l'approbation est bien liée. Rien d'autre n'a changé.
- **« NON RÉUSSIE »** : conservez les lignes affichées ; elles distinguent *enregistrement absent*, *clé absente* et *authenticité invalide*. Ne remplacez ni ne régénérez la clé : décidez-le après lecture.

## 5. Ce qu'il ne faut pas faire
Ne copiez pas la clé, ne la placez pas dans une variable d'environnement, ne la collez nulle part. Ne lancez pas la commande depuis un environnement dont `LOCALAPPDATA` a été vidé : elle ne trouverait pas vos fichiers.

## 6. Après le rejeu
- **Ce que vous pouvez me transmettre** : uniquement le verdict affiché (« RÉUSSIE » ou « NON RÉUSSIE ») et les 6 lignes de sortie du test. Elles ne contiennent ni clé ni secret.
- **Ce que le résultat change** : une réussite ferme le dernier test historique qui exigeait votre clé (`test_current_pre_status_revalidates_the_persisted_hold_and_build_approval`). Elle ne lève aucun HOLD et n'autorise rien.
- **Si votre machine n'est pas celle qui porte le magasin PRE** (fixe ou portable) : `k1-etat` le dit (✘) ; lancez alors la procédure sur la machine qui porte `%LOCALAPPDATA%\Obsidia\p1_native_pre\…`.
- **Consulter cette procédure au terminal** : `python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-procedure`.
