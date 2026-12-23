# Procédure de ratification — préparée, NON exécutée (dossier de décision)

**Statut** : aucune ratification, aucune signature, aucun challenge, aucune admission n'a été faite. Ce document prépare la procédure exacte ; **l'assistant ne ratifie pas à votre place et ne peut pas le faire** (aucune commande de P1 ne ratifie ; la ratification est un acte humain constituant hors CLI).

## 1. Ce qu'est (et n'est pas) la ratification ici

| Acte | Nature | Fait ? |
|---|---|---|
| Ratification de la Constitution V0.3 (texte exact, hash exact) | acte constituant humain | **NON** (`CONSTITUTION_RATIFIED = FALSE`) |
| Validation juridique externe | avis d'un conseil qualifié, daté, sur le texte et les juridictions | **NON** (`LEGAL_VALIDATION = PENDING`) |
| Principes D1 à D8 | décisions de principe | oui, closes ; elles ne valent pas ratification |
| Acte D10-D12 signé personnellement | signature valide sur le hash et le périmètre exacts | oui ; ne qualifie pas l'autorité constituante (`constituent_authority_qualified = false`) |
| Reconnaissance de la racine G4Q, du registrar C655, du témoin C675, des émetteurs civils, du vérificateur C132 | décisions constituantes 1 à 7 | **NON** (politique racine à l'état de candidat ; `G4Q = HOLD`) |
| Autorisation d'exécution | KX108, par opération | **NON** (`FREEZE`, `RELEASE`, `VOIE_B` = HOLD) |

Ces actes sont **distincts** : ratifier ne reconnaît pas une racine, n'autorise aucune exécution et n'active rien.

## 2. Préconditions (à réunir AVANT l'acte, dans cet ordre)

1. **Texte figé** : la version exacte de la Constitution à ratifier, avec son empreinte SHA-256 (sources : `P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/`, `SOURCE_MANIFEST_SHA256.json`). Toute modification après ce point impose de recommencer.
2. **Décisions constituantes** : les 22 dispositions en `CONSTITUENT_DECISION_REQUIRED` (matrice R08) et les décisions 1 à 7 du dossier constituant, matérialisées (racine, pouvoirs, cycle de vie, registrar C655, témoin C675, émetteurs civils, vérificateur C132) ; question 8 (anti-retour-arrière) tranchée ou reportée expressément.
3. **Consultation juridique** : l'avis qualifié sur les sept axes du dossier de consultation (`OBSIDIA_02_Dossier_Consultation_Juridique_V0.3.docx`), daté, portant sur l'empreinte du texte figé.
4. **Identité** : selon la forme d'acte retenue, l'attestation d'identité civile et la liaison identité-clé (dossier Identité).
5. **Absence de ratification implicite** : aucune signature existante (D10-D12, politique racine candidate) ne sert de ratification.

## 3. Procédure exacte

| Étape | Qui | Acte | Vérification en lecture seule | Arrêt si |
|---|---|---|---|---|
| R0 | opérateur | contrôler l'état et les empreintes | `admin status` ; `fonctions fondateur k1-etat` n'est pas requis | divergence d'empreinte : HOLD, conserver l'état |
| R1 | vous | choisir la **forme de l'acte** (signature numérique d'un dossier, acte notarié ou autre) avec votre conseil | — | forme non décidée |
| R2 | vous + conseil | établir la **déclaration** à signer (texte, hash, périmètre, effets exclus) | relire le hash du texte dans `SOURCE_MANIFEST_SHA256.json` | hash différent |
| R3 | opérateur | si la forme est une signature numérique : `admin founder signature-prepare --declaration D --constitution C --output O [--lifetime-seconds N]` produit un **dossier frais avec nonce** | le dossier exige un nonce neuf et expire ; ne jamais réutiliser un nonce consommé | nonce déjà consommé ou dossier expiré |
| R4 | **vous seul, hors machine ou hors CLI** | signer le payload exact avec VOTRE clé | — | payload modifié |
| R5 | opérateur | `admin founder signature-import --dossier … --response … --output …` | le paquet importé correspond au dossier | réponse incohérente |
| R6 | opérateur | `admin founder signature-verify --declaration … --constitution … --package … --replay-db … --output …` | `cryptographic_signature_valid = true`, `declaration_matches = true` | tout `false` |
| R7 | opérateur | `admin founder signature-consume-g4q …` seulement si la politique constituante le prévoit | reçu de consommation du nonce | politique non reconnue : HOLD |
| R8 | vous + conseil | **ratification proprement dite** (acte constituant humain) sur le hash exact ; conservation de l'acte et de sa preuve | l'acte référence le hash du texte | texte ou hash différents |
| R9 | opérateur | enregistrer l'acte dans le dossier de preuves ; mettre à jour les états ; **ne rien activer** | `CONSTITUTION_RATIFIED` change seulement si l'acte R8 existe | acte absent |

Les chemins de fichiers donnés aux commandes `admin` doivent être **absolus**. Les commandes R3 à R7 ont déjà servi pour D10-D12 ; leur usage ici exige des dossiers neufs.

## 4. Ce qui reste hors de la ratification

Reconnaissance de la racine et des émetteurs (G4Q), attestations C132 indépendantes, ancrage anti-retour-arrière, registrar C655 et publication C675/C875, décision KX108 par opération, Writer et activation : **chacun a sa propre procédure** (voir `P1_CONSOLIDATION/08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md`). `FREEZE`, `RELEASE` et `VOIE_B` restent en HOLD jusqu'à un acte distinct.

## 5. Interdits pour l'assistant

Ne pas lancer R3 à R7, ne pas signer, ne pas fabriquer d'attestation, ne pas réutiliser un nonce, ne pas présenter une signature valide comme une ratification. KX108_ONLY ; KX108_AUTHORITY = UNCHANGED.
