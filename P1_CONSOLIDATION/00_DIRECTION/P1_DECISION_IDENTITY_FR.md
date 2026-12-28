# Décision Identité — quatre notions à ne jamais confondre (dossier de décision)

**But** : distinguer ce qui est **déjà établi** de ce qui ne l'est pas. Ce dossier ne signe rien, n'admet rien et n'émet aucun challenge.

| Notion | Ce que c'est | État au 24/12/2026 | Preuves existantes | Ce que cela ne prouve PAS |
|---|---|---|---|---|
| **1. Possession cryptographique locale** | Vous contrôlez une clé : l'enregistrement PRE persisté est revalidé avec VOTRE clé locale (HMAC K1, protégée par DPAPI) ; signatures personnelles de payloads exacts | **ÉTABLIE** : K1_FOUNDER_REPLAY = PASS (votre exécution du 24/12 : 1 passed en 0,61 s, déclaré par vous) ; acte D10-D12 signé personnellement (signature valide sur le hash et le périmètre exacts, nonce consommé) ; reçu G4P historique de possession (PC2) | `P1_FOUNDER_QUALIFICATIONS_V1.json` ; `14_D10_D12_SIGNATURE_CLOSURE/` ; `04_PREUVES/INDEX_DES_PREUVES.json` | votre identité civile ; une reconnaissance par une autorité ; une autorisation KX108 ; la fraîcheur présente du G4P historique |
| **2. Identité civile** | Un émetteur indépendant atteste que la personne qui détient la clé est vous | **NON ÉTABLIE** | aucune | tout : aucune attestation actuelle, aucune liaison identité-clé signée |
| **3. Reconnaissance fondatrice** | La politique racine G4Q reconnaît votre racine, vos scopes et vos émetteurs ; G4Q admet votre liaison identité-clé | **NON ÉTABLIE** : politique racine signée à l'état de CANDIDAT (signature valide, `root_recognized = false`, `authorizing = false`) ; admission civile G4Q = HOLD | `03_AUTORITES/G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json` | qu'une signature de candidat vaille confiance reconnue |
| **4. Autorité constitutionnelle** | La Constitution est ratifiée et vous exercez le pouvoir constituant dans ses limites | **NON ÉTABLIE** : Constitution V0.3 candidate, non ratifiée ; l'article 31 attribue au fondateur le pouvoir constituant initial dans le texte candidat ; KX108 reste seule autorité d'exécution (articles 31, 33, 36, 39-40) | `01_CONSTITUTION/SOURCES_REFERENCE_V03/` | une ratification, une validation juridique, une activation |

## Qui peut fournir quoi

| Pièce | Fournie par | Peut-elle l'être par vous ? | Peut-elle l'être par l'assistant ? |
|---|---|---|---|
| Preuve de possession (K1, signatures) | vous | oui | **non** (jamais ; la clé n'est ni lue ni copiée) |
| Attestation d'identité civile, chaîne publique, liaison identité-clé signée, révocation courante | émetteur indépendant reconnu | **non** (le constituant ne peut pas fabriquer cette preuve) | **non** |
| Reconnaissance de la racine, des scopes et des émetteurs | politique constituante (décisions 1 à 7) | oui, par acte vérifiable | **non** |
| Ratification | processus constituant et validation juridique externe | à votre acte, hors CLI | **non** |

## Ordre causal minimal (extrait de la procédure unique des actes humains)

1. Matérialiser la politique d'autorité selon les décisions déjà prises (ne pas rouvrir D1-D12).
2. Revue juridique, si requise, sur le texte et le hash exacts.
3. Identité civile : l'émetteur reconnu fournit attestation, FounderKeyBinding signé, chaîne publique et état de révocation courant. Acte hors runtime.
4. Reconnaissance : vous formalisez l'acte de confiance et reconnaissez l'émetteur dans un périmètre précis.
5. Ne jamais confondre : une signature valide n'est pas une reconnaissance ; une certification civile n'est pas une nomination (article 32).

## Vérifications en lecture seule disponibles aujourd'hui

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-etat
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin status
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin founder g4q-policy-verify-candidate --policy C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json
```
**Utilisez un chemin ABSOLU** : les zones natives s'exécutent depuis le dossier du runtime ; un chemin relatif donne un HOLD « fichier introuvable » (vérifié le 24/12). Résultat attendu de la dernière (vérifié le 24/12) : `cryptographic_signature_valid = true`, `root_recognized = false`, `authorizing = false`. Aucune de ces commandes ne signe, n'émet de challenge, n'admet de preuve ni ne modifie de registre.

## Comment répondre

Rien à répondre pour la notion 1 (faite). Pour les notions 2 à 4, indiquer quel émetteur civil envisager et le périmètre de reconnaissance, ou « différer ». KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.
