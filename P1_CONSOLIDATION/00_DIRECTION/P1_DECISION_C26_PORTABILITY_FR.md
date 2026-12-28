# Décision C26 — Assurance anti-rollback entre vos deux machines (dossier de décision)

**But** : comparer les modèles d'assurance selon leur **portabilité entre votre portable et votre fixe**, leur **indépendance** et leurs **conditions de récupération**. Il complète `P1_C26_ASSURANCE_MODELS_FR.md` (fiches détaillées M1 à M4). **Rien n'est installé ; aucun matériel ni TPM n'est modifié ; aucun choix n'est fait à votre place.**

## 1. Ce qu'on cherche à empêcher

Qu'on **restaure un ancien état complet** (disque, sauvegarde) sans que P1 s'en aperçoive. P1 sait déjà vérifier une déclaration de témoin signée (Ed25519) et détecter une restauration par `ancrage fraicheur` ; il lui manque un **témoin** dont l'état ne recule pas avec le disque. État : vérificateur construit ; client de témoin NON construit ; indépendance NON établie ; `ANTI_ROLLBACK_NOT_PROVEN`.

## 2. Vos deux machines (faits connus)

| Machine | Nom | Ce qu'on sait | Ce qu'on ignore |
|---|---|---|---|
| Portable | DESKTOP-Q5MD7J7 | TPM 2.0 Intel **déclaré par vous** (D8 du 12/12 : NV_DefineSpace, NV_Increment, NV_Read, NV_ReadPublic, NV_Certify disponibles ; 12 emplacements NV existants) ; clé K1 locale protégée par DPAPI ; autorisation propriétaire du TPM **absente** ; aucun emplacement choisi ni défini | aucun TPM n'a été sondé par l'assistant ; l'état actuel du TPM |
| Fixe | DESKTOP-SDOG0EL | existe, héberge d'autres chantiers | **présence et état d'un TPM : jamais sondés** ; disponibilité en continu |

## 3. Les modèles et vos machines

| Modèle | Portabilité entre vos deux machines | Indépendance | Récupération |
|---|---|---|---|
| **M1 Témoin sur l'autre machine** | Symétrique : le fixe peut témoigner pour le portable et inversement (témoignage croisé) ; une déclaration signée est un fichier qui voyage | Moyenne : même exploitant, même réseau, mêmes sauvegardes possibles | Si la machine témoin est perdue : le dernier compteur est perdu, rupture de chaîne à consigner par une décision humaine ; la clé du témoin doit être sauvegardée à part |
| **M2 Témoin distant** | Totale : utilisable depuis les deux machines et de n'importe où | Forte si l'exploitant est un tiers, moyenne si c'est vous | Changer de témoin : rotation de clé et rupture de chaîne consignées ; la clé publique du témoin est conservée hors ligne |
| **M3 TPM** | Aucune : le compteur est lié à UNE machine ; le fixe aurait son propre compteur (s'il a un TPM) ; rien ne se transporte d'une machine à l'autre | Moyenne : indépendant du disque mais contrôlé par la même machine et la même personne | Réinitialisation, effacement ou remplacement du TPM : compteur perdu ; ré-ancrage humain et second témoin nécessaires |
| **M4 Combinaisons** | Dépend : par exemple TPM du portable + témoin sur le fixe donne une portabilité partielle | La plus forte si les exploitants et supports diffèrent | Un témoin perdu est toléré si une règle de quorum le prévoit ; règle et arbitrage à définir |

## 4. Scénarios : qu'est-ce qui est détecté ? (raisonnement sur les mécanismes, aucune expérience n'a été faite)

| Scénario | M1 (portable ↔ fixe) | M2 (témoin distant) | M3 (TPM du portable) | M4 (TPM + autre machine) |
|---|---|---|---|---|
| a. Restauration du disque du **portable** seul | détecté si le fixe n'est pas restauré | détecté | détecté (le compteur matériel n'a pas reculé) | détecté |
| b. Restauration du disque du **fixe** seul | détecté si le portable n'est pas restauré (témoignage croisé) | détecté | non couvert (le TPM du portable ne protège pas le fixe) | détecté par le témoin du portable |
| c. Restauration **simultanée** des deux depuis une même sauvegarde | **non détecté** | détecté si le témoin n'est pas restauré avec | détecté pour le portable ; fixe non couvert | détecté pour le portable ; fixe selon le témoin |
| d. Remplacement ou réinitialisation du matériel du portable | non concerné | non concerné | **compteur perdu** : anomalie visible mais non distinguable d'une réinitialisation légitime ; ré-ancrage humain | couvert par l'autre témoin |
| e. Perte de la machine ou du service témoin | le dernier compteur disparaît | idem ; rotation possible | non concerné | tolérée si le quorum le prévoit |
| f. Attaquant contrôlant la ou les machines ET le témoin | non protégé | non protégé s'il contrôle aussi le service | non protégé | non protégé s'il contrôle tous les composants |

## 5. Les trois options de la question 8 du dossier constituant (rappel)

« Quelle forme d'ancrage anti-retour-arrière sera exigée ? » Options préparées : (1) **témoin externe reconnu** avec état monotone durable hors runtime ; (2) **composant matériel** avec compteur non restaurable et attestation vérifiable ; (3) **report** sans prétention anti-retour-arrière (`ANTI_ROLLBACK_NOT_PROVEN` conservé, transitions qui l'exigent laissées en HOLD). Les modèles M1 et M2 relèvent de l'option 1 ; M3 de l'option 2 ; M4 les combine. Aucune option n'autorise seule un Writer ou une action KX108.

## 6. Ce que chaque choix déclenche (après votre décision seulement)

- **M1** : construction d'un client de témoin local (non construit) ; choix de la machine témoin ; sauvegarde séparée de la clé du témoin.
- **M2** : choix de l'exploitant ; client de témoin avec effet réseau sortant à autoriser explicitement ; clé publique du témoin.
- **M3** : votre **autorisation propriétaire** du TPM ; choix d'un emplacement NV (opération qui modifie l'état matériel) ; client TPM ; sondage préalable du fixe si vous voulez l'utiliser.
- **M4** : règle de quorum, d'arbitrage et de remplacement.

## 7. Ce qu'aucun modèle ne règle

L'indépendance au sens d'un **tiers reconnu** : elle dépend de la politique constituante (décisions 5 et 7 du dossier constituant : témoin C675 et vérificateur C132 reconnus). Un modèle choisi ne devient pas « reconnu » par construction.

## 8. Comment répondre

Une réponse suffit : « C26 : modèle = M?, machine ou exploitant témoin = …, fréquence d'ancrage = …, règle en cas de désaccord = … » (ou « report »). KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.
