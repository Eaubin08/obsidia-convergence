# P1 — Architecture de qualification indépendante : C26 et C132 (compatible avec vos deux machines)

**Statut** : dossier de conception et de procédures. **Rien n'est installé, activé ni modifié sur vos machines** ; aucune décision n'est prise à votre place ; aucune des deux machines n'est supposée devoir devenir souveraine. KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.

## 1. C26 et C132 : deux objectifs à ne jamais confondre

| | **C26** | **C132** |
|---|---|---|
| Nature | capacité du **produit** P1 | sous-système du **noyau** (mesures de règles, PRE) |
| Objectif | détecter qu'un **état persisté de P1** (organisation, missions, mémoire) a été **restauré à un état antérieur** | fournir des **mesures de règles attestées par un vérificateur indépendant** : condition d'un PRE ALLOW authentique ; et un **checkpoint de son registre** avec témoin externe |
| Ce que ça protège | la **fraîcheur** de l'état (anti-rollback) | l'**autorité d'une décision** (la mesure vient d'un tiers reconnu) |
| Qui produit la preuve | un **témoin monotone** (compteur strictement croissant, signature Ed25519) | un **vérificateur C132 indépendant** (organisation ou personne tierce reconnue) ; le Fondateur et l'opérateur évalué ne peuvent pas l'être |
| Ce qui existe | `fonctions ancrage contrat | etat | fraicheur | enregistrer` : vérificateur de déclaration signée, détection de restauration ; **aucun témoin enregistré** | `admin c132 checkpoint-export | witness-request | witness-review`, `admin verifier measurement-challenge | measurement-review`, `admin sigma collect` : préparation et revue, jamais reconnaissance (`witness_recognized = false`) |
| Ce qui manque | client de témoin ; choix du modèle ; clé publique du témoin | vérificateur indépendant reconnu ; attestation fraîche signée ; témoin C675 reconnu |
| Décision liée | C26 / question 8 : forme d'ancrage anti-retour-arrière | décisions constituantes 5 (témoin C675) et 7 (vérificateur C132) |
| Ce que son absence bloque | l'affirmation « l'état n'a pas reculé » (`ANTI_ROLLBACK_NOT_PROVEN`) | les 124 parcours conditionnels (SKIP natifs, jamais levés), tout PRE ALLOW authentique |

**Point commun** : tous deux ont besoin d'un **état monotone hors du disque évalué**. **Différence décisive** : C26 peut être qualifié avec un simple témoin ; C132 exige en plus un **tiers reconnu** qui mesure. Résoudre l'un ne résout pas l'autre : un témoin C26 n'est pas un vérificateur C132.

## 2. Mécanismes déjà construits dans le patrimoine (inventaire)

| Mécanisme | Où | Ce qu'il fait | État |
|---|---|---|---|
| Vérificateur de témoin C26 | `fonctions ancrage` (runtime P1) | vérifie signature Ed25519, tête d'état liée, croissance du compteur ; détecte la restauration | construit, qualifié en laboratoire ; aucun témoin |
| Checkpoint et revue de témoin C132 | `admin c132 checkpoint-export | witness-request | witness-review` | exporte le checkpoint du registre de laboratoire ; prépare la demande au témoin ; vérifie un reçu signé fourni **sans le reconnaître** | construit ; `ANTI_ROLLBACK_NOT_PROVEN` ; `witness_recognized = false` |
| Défi et revue d'attestation de mesure | `admin verifier measurement-challenge | measurement-review` | défi frais, revue d'une attestation fournie par un vérificateur | construit ; aucun vérificateur reconnu |
| Mesures Sigma natives | `admin sigma collect` | collecte des observations locales authentiques puis passe par le Guard | construit ; mesures locales ≠ attestation indépendante |
| Ancres de mandats | `admin founder mandate-anchor-request | mandate-anchor-verify` | demande et vérifie une ancre d'état de mandat (C675) | `PUBLISHED_LAB_ONLY` |
| Témoin expérimental à deux machines | `Desktop\OBSIDIA_REORGANISATION\OBSIDURE\SOURCES_HISTORIQUES\G592_OBSIDURE_NATIVE_CERTIFIER_V1` (et G596) | une machine observe une exécution **défiée** sur une autre, signe en Ed25519 **uniquement** les preuves de frontière reçues ; service par socket, génération de clés | historique, **expérimental, non souverain, non intégré à P1** ; ne prouve pas l'attestation par un tiers |
| Horodatage RFC 3161 | `…\SOURCES_GIT_WORKTREES\G575_OBSIDURE_PC2_VERIFY\docs\RFC3161.md` | contrôle de l'outillage local (`openssl ts`), validation du schéma d'ancre, sondage de la joignabilité de TSA | outillage et schéma ; ne prouve pas « le plus récent » ; non intégré à P1 |
| Compteur matériel TPM | D8 (12/12, déclaration du Fondateur) | primitives NV signalées disponibles sur le portable ; aucun emplacement défini ; autorisation propriétaire absente | déclaré, non revérifié ; **aucun client** |

## 3. Architecture cible : des RÔLES, pas des machines

| Rôle | Fonction | Contraintes d'indépendance |
|---|---|---|
| **W — témoin monotone** | tient le compteur et signe (C26) ; peut aussi témoigner du checkpoint du registre C132 | hors du stockage de l'état témoigné ; jamais restauré avec lui |
| **V — vérificateur C132** | mesure et atteste (C132) | tiers reconnu ; ni le Fondateur, ni l'opérateur évalué, ni le produit évalué |
| **O — opérateur évalué** | exécute P1 et produit l'état | ne peut ni se témoigner ni se vérifier lui-même |
| **A — arbitre** | reconnaît les clés publiques, tranche les désaccords, consigne les ruptures de chaîne | le Fondateur ; son identité reste distincte de la reconnaissance (dossier Identité) |
| **K — porteur de clé** | garde la clé privée de W ou de V | clé jamais copiée sur le disque de O ; sauvegarde séparée |

**Portabilité des rôles** : un rôle est une **déclaration signée liée à une clé publique**, pas une propriété d'une machine. Un rôle change de support par un **acte de transfert** : nouvelle clé publique reconnue par A, **rupture de chaîne consignée** (dernier compteur de l'ancien support, premier du nouveau), ancien support révoqué. Ainsi ni le portable ni le fixe ne devient définitivement souverain ; chacun peut tenir ou quitter un rôle.

### Configurations possibles (aucune n'est imposée)

| Configuration | W | V | O | Remarque |
|---|---|---|---|---|
| K1 | fixe | tiers externe | portable | W indépendant du disque de O ; V à trouver |
| K2 | portable | tiers externe | fixe | symétrique de K1 |
| K3 | témoin distant | tiers externe | portable ou fixe | la plus portable ; effet réseau sortant à autoriser |
| K4 | TPM du portable + fixe | tiers externe | portable | double témoin ; TPM lié au portable |
| K5 | témoignage croisé fixe ↔ portable | tiers externe | les deux | chaque machine témoigne pour l'autre ; **ne résiste pas à la restauration simultanée des deux** |

## 4. Perte, restauration, remplacement, compromission

| Événement | Rôle touché | Détection | Récupération | Ce qui est perdu |
|---|---|---|---|---|
| Restauration du disque de O | O | W signale un compteur plus avancé que l'état (`ancrage fraicheur`) | rétablir l'état du dernier compteur de W ou consigner la rupture | l'état postérieur au point restauré, s'il n'a pas été sauvegardé à part |
| Restauration de W avec O (même sauvegarde) | W et O | **non détectée** par un témoin unique | exige un second témoin ou un témoin tiers (K3, K4) | la garantie |
| Perte de la machine W | W | absence de signature | acte de transfert de rôle vers un nouveau support ; rupture consignée | la continuité du compteur |
| Remplacement matériel du support de W (TPM compris) | W | compteur remis à zéro : anomalie visible, indistinguable d'une réinitialisation légitime | ré-ancrage humain par A ; second témoin recommandé | le compteur matériel |
| Compromission de la clé de W | W | contradiction avec un autre témoin ou audit | révocation de la clé, nouveau témoin, réexamen de tout état signé depuis la compromission | la confiance dans les ancres antérieures à la révocation |
| Compromission de O | O | contradiction entre états et ancres | isolement, restauration d'un état attesté, enquête | l'état postérieur |
| Défaillance de V | V | absence d'attestation fraîche | PRE reste HOLD ; aucun contournement | rien (le refus est le comportement sûr) |

## 5. Procédures d'installation et de qualification (PRÉPARÉES, NON EXÉCUTÉES)

**Règle** : rien ne s'exécute avant votre décision écrite sur le modèle (M1 à M4 du dossier de portabilité) ; chaque étape indique ce qu'elle modifie.

| Étape | Ce qu'elle fait | Commande ou acte | Modifie | Reprise arrière |
|---|---|---|---|---|
| I0 | consigner la décision (modèle, rôles, supports, exploitant, fréquence, règle de désaccord) | acte écrit du Fondateur | rien | — |
| I1 | générer la paire de clés Ed25519 du témoin **sur son propre support** | outil du support choisi (le mécanisme historique G592 propose une génération ; à requalifier avant usage) | le support témoin | supprimer la paire |
| I2 | transmettre **la clé publique seulement** à P1 | fichier de clé publique (base64) | rien dans P1 | — |
| I3 | produire une première déclaration de témoin (compteur 1, tête d'état de P1) | acte du témoin | le support témoin | — |
| I4 | enregistrer l'ancre dans P1 | `fonctions ancrage enregistrer --etat ÉTAT --temoin DÉCLARATION --cle-publique-b64 CLÉ` | journal d'ancres de P1 (ajout seul) | l'historique est conservé |
| Q1 | qualification : fraîcheur normale | `fonctions ancrage fraicheur --etat ÉTAT --temoin-courant DÉCLARATION --cle-publique-b64 CLÉ` | rien | — |
| Q2 | qualification : restauration simulée (copie d'un état ancien) | mêmes commandes, état antérieur | rien | — |
| Q3 | qualification : témoin altéré, compteur qui recule, clé inconnue | mêmes commandes avec pièces falsifiées de LABORATOIRE | rien | — |
| Q4 | qualification : perte du témoin et transfert de rôle | acte de transfert consigné ; nouvelle clé | support témoin | rétablir l'ancien rôle |
| Q5 | (C132) checkpoint et revue de témoin du registre | `admin c132 checkpoint-export --db … --output …` puis `witness-request`, puis `witness-review` avec le reçu signé du témoin | fichiers de sortie nouveaux | — |
| Q6 | (C132) défi et revue d'attestation d'un vérificateur tiers | `admin verifier measurement-challenge …` puis `measurement-review …` | fichiers de sortie nouveaux | — |
| Q7 | consigner : reçu de qualification avec empreintes ; indépendance observée vs revendiquée | reçu de campagne | dossier de preuves | — |

**Chemins** : les commandes `admin …` exigent des chemins **absolus**. **Les étapes I1 à I4, Q4 et Q6 modifient un support ou exigent un tiers : elles ne sont pas lancées.** Les étapes Q1 à Q3 se rejouent en laboratoire avec des pièces fictives dès qu'un client existe.

## 6. Ce que cette architecture n'établit pas

L'indépendance d'un témoin ou d'un vérificateur n'est établie ni par sa construction, ni par sa qualification en laboratoire : elle dépend de la **reconnaissance constituante** (décisions 5 et 7). Aucune de ces configurations n'autorise une exécution ; les HOLD ne sont levés par aucune d'elles.
