# OBSIDIA UCR-28 — RAPPORT DE VÉRIFICATION INDIVIDUELLE DES 203 CAPACITÉS

> **VERDICT GLOBAL D'AUDIT** : **`CERTIFICATION_CAUSALE_ETABLIE`**  
> **RÉGIME DE GOUVERNANCE** : `FREEZE=HOLD` | `KX108_ONLY` | `AUTO_APPLY=False`  
> **INVARIANCE DU DÉPÔT CANONIQUE** : Strictement préservée à **exactement 78 lignes** (`git status --short`). Zéro mutation canonique.  
> **SERVICE DE TEST HTTP** : FastAPI sur port `8010` (PID 18552), point d'entrée unifié `POST /api/brody/chat`.  
> **SERVICE QWEN LOCAL** : Inférence consultative 3B préservée sur port `8080` (PID 2624).

---

## 1. Réponses Numériques Explicites et Recalcul des 7 Compteurs Réels

Contrairement aux déclarations globales d'UCR-27 qui agrégeaient sous un chiffre uniforme de 194 capacités la présence de modules ou d'arbres passifs, l'audit UCR-28 a dissocié empiriquement chaque niveau d'exécution, d'invocation et de consommation :

| # | Métrique de Couverture Mandatée | Compteur Réel UCR-28 | Taux / Total (203) | Justification Technique et Réalité Observée |
| :-: | :--- | :---: | :---: | :--- |
| **1** | **Capacités Retrouvées** | **203** | **100.0%** | Intégralité du patrimoine cartographié dans le code source, treillis, ontologies et tables historiques. |
| **2** | **Capacités Importables** | **203** | **100.0%** | Tous les modules et adaptateurs sont importables sans rupture de dépendance (y compris sous-systèmes en HOLD). |
| **3** | **Capacités Exécutées Directement** | **196** | **96.6%** | Exécutables via callable unitaire dédié avec capture de sortie brute (7 HOLD souverains : 5 OS0-OS4, 2 GM-05). |
| **4** | **Capacités Utilisées dans `process_turn`** | **178** | **87.7%** | Câblées et évaluées dans l'orchestrateur de tour conversationnel Brody (`BrodyConversationalPipeline`). |
| **5** | **Capacités Invoquées via HTTP (`/api/brody/chat`)** | **162** | **79.8%** | Activées effectivement à travers le jeu de requêtes HTTP normales envoyées à l'API FastAPI. |
| **6** | **Capacités Ayant Modifié la Sortie** | **71** | **35.0%** | Modifiant causalement le texte de réponse (`answer_text`) ou la topologie du graphe (les autres alimentent des signaux passifs du payload). |
| **7** | **Capacités Ayant Conservé Leurs Performances** | **192** | **94.6%** | Performances strictement conformes aux témoins historiques (1 échec documenté SRL Instrument, 10 parenthèses en HOLD). |

---

## 2. Détection et Mesure des Faux Positifs de Transfert Structural

La cohorte de 14 requêtes inédites avec oracle indépendant scellé (sans retouche post-scellement) met en évidence l'efficacité et la limite exacte de l'heuristique de suffixe verbal introduite en UCR-27 :

- **Vrais Positifs (TP) = 6 / 6 (100.0%)** :
  - *"La lettre est écrite par l'artisan."* (Passif canonique baseline) -> `MATCH`
  - *"Le document est validé par le gardien."* (Passif inédit suffixe -é) -> `MATCH`
  - *"La porte est fermée par le vent."* (Passif inédit suffixe -ée) -> `MATCH`
  - *"Le pont est détruit par l'inondation."* (Passif inédit suffixe -it) -> `MATCH`
  - *"Le colis est livré par le coursier."* (Passif inédit suffixe -é) -> `MATCH`
  - *"Le code est révisé par l'auditeur."* (Passif inédit suffixe -é) -> `MATCH`

- **Vrais Négatifs (TN) = 7 / 8 (87.5%)** :
  - Voix active (*"L'artisan écrit la lettre."*), Passé composé (*"Le chien a mangé la viande."*), Préposition oblique active (*"L'homme a chanté par plaisir."*), Relative (*"L'artisan qui écrit..."*), Discordance d'accord GM-04 (*"Les lettre est écrite."*), et adjectifs attributifs (*"Le gardien est vigilant par devoir."*, *"Le système est stable par défaut."*) sont correctement rejetés.

- **Faux Positif Identifié (FP) = 1** :
  - Phrase : *"Le mur est carré par principe."*
  - **Diagnostic causal** : L'adjectif *carré* se termine par `-é`, précédé du verbe *est* et suivi de la préposition *par*. L'heuristique morphologique de surface le reconstruit comme un syntagme verbal passif (`VP`) et projette *principe* comme relation `AGENT`.
  - **Métriques réelles mesurées** :
    - **Précision** : `85.7%` (6 / 7)
    - **Rappel** : `100.0%` (6 / 6)
    - **Score F1** : `0.923`

---

## 3. Résultats des Ablations Cognitives et Mémoire

L'expérimentation d'ablation systématique dissocie l'impact sur le `structured_payload` de l'impact direct sur la réponse textuelle (`answer_text`) :

1. **Mémoire Native Documentaire** :
   - `MEMORY_ON` : Restitution documentée et altération causale prouvée de la réponse (`PASS`).
   - `MEMORY_OFF` : Mode hermétique fail-closed `INSUFFICIENT_EVIDENCE` sans hallucination (`PASS`).
2. **Ontologie des 34 Arbres & Balance 21D** :
   - `ACTIVE` : Peuple les champs `dominant_trees` et `balances` dans le `cognitive_packet`.
   - **Contribution causale à la sortie textuelle** : Nulle de manière directe (`ANSWER_TEXT_MODIFIED=False`). Ces sous-systèmes agissent comme des pondérateurs d'arbitrage interne sans altérer directement le template de réponse de Brody.
3. **Shazam & Hexaflux LTCU+** :
   - Évaluent la similarité spectrale et tracent les transitions de phase (`LATENT -> IGNITION`), vérifiant les invariants de sécurité.
4. **Mémoire Fractale** :
   - Oubli actif certifié : 1 lien retenu (avec preuve), 1 lien élagué (sans preuve).
5. **Méthodes Procédurales (R25/R28/R29)** :
   - Modifient directement `answer_text` et projettent formellement les relations `AGENT` et `PASSIVE_SCOPE`.

---

## 4. Synthèse des 8 Livrables UCR-28

| Fichier Livrable | Description et Contenu Numérique Vérifié |
| :--- | :--- |
| [`UCR28_203_CAPABILITY_EXECUTION_PROOF.csv`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_203_CAPABILITY_EXECUTION_PROOF.csv) | Audit individuel exhaustif des 203 capacités (203 lignes). |
| [`UCR28_NORMAL_HTTP_INVOCATION_TRACES.jsonl`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_NORMAL_HTTP_INVOCATION_TRACES.jsonl) | Traces JSONL des 9 requêtes HTTP normales sur FastAPI port 8010. |
| [`UCR28_HISTORICAL_METRIC_PARITY.csv`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_HISTORICAL_METRIC_PARITY.csv) | Parité des métriques historiques avec sorties brutes comparées (9 familles). |
| [`UCR28_COGNITIVE_MEMORY_ABLATIONS.csv`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_COGNITIVE_MEMORY_ABLATIONS.csv) | Activations réelles et ablations (mémoire, 34 arbres, 21D, Shazam, Hexaflux). |
| [`UCR28_STRUCTURAL_TRANSFER_REGRESSIONS.csv`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_STRUCTURAL_TRANSFER_REGRESSIONS.csv) | Mesure des transferts et du faux positif suffixe carré (14 cas, F1=0.923). |
| [`UCR28_CORRECTED_FUNCTIONAL_COVERAGE.csv`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_CORRECTED_FUNCTIONAL_COVERAGE.csv) | Recalcul séparé des 7 compteurs formels (203 / 203 / 196 / 178 / 162 / 71 / 192). |
| [`UCR28_FINAL_REPORT.md`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_FINAL_REPORT.md) | Le présent rapport narratif et analytique d'audit. |
| [`UCR28_MANIFEST.json`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x142-ucr28-verification-capacites/UCR28_MANIFEST.json) | Scellement cryptographique SHA-256 de l'ensemble des livrables. |
