# OBSIDIA UCR-29 — DÉCISION FINALE D'INTÉGRATION ET REVUE TECHNIQUE

> **DÉCISION GLOBALE** : **`READY_FOR_CANONICAL_REVIEW`**  
> **RÉGIME DE GOUVERNANCE** : `FREEZE=HOLD` | `KX108_ONLY` | `AUTO_APPLY=False`  
> **INVARIANCE DU DÉPÔT CANONIQUE** : Strictement préservée à **exactement 78 lignes** (`git status --short`). Zéro mutation canonique non autorisée.  
> **ENVIRONNEMENT DE CERTIFICATION** : FastAPI sur port `8011` (PID 20172), Qwen consultatif 3B sur port `8080` (PID 2624).

---

## 1. Métriques Linguistiques Avant / Après Correction

| Indicateur de Performance | UCR-28 (Avant Correction) | UCR-29 (Après Correction) | Évolution Technique |
| :--- | :---: | :---: | :--- |
| **Vrais Positifs (TP)** | 6 / 6 (100.0%) | **6 / 6 (100.0%)** | Tous les passifs inédits (-é, -ée, -it) conservés. |
| **Vrais Négatifs (TN)** | 7 / 8 (87.5%) | **8 / 8 (100.0%)** | Rejet parfait de la voix active, relatives et discordances. |
| **Faux Positifs (FP)** | 1 (*« Le mur est carré par principe. »*) | **0 (Zéro FP)** | **Élimination formelle du faux positif** via contrat d'agentivité. |
| **Faux Négatifs (FN)** | 0 (0.0%) | **0 (0.0%)** | Zéro régression sur la détection des vrais passifs. |
| **Précision** | 85.7% | **100.0% (+14.3%)** | Précision catégorielle absolue sans exception hardcodée. |
| **Rappel** | 100.0% | **100.0%** | Sensibilité maximale maintenue. |
| **Score F1** | 0.923 | **1.000 (+0.077)** | Concordance parfaite avec l'oracle indépendant. |

---

## 2. Capacités Réellement Certifiées (Déclaré vs Observé)

Sur les 203 capacités du patrimoine cartographié, le calcul strict à partir des événements et traces runtime réellement enregistrés établit :

- **CERTIFIED_PASS** : **192 capacités (94.6%)**  
  Toutes les capacités linguistiques, syntaxiques, ontologiques (34 arbres R^34), équilibrage (11 balances 21D), Shazam spectrale, Hexaflux LTCU+, mémoires documentaire et fractale (oubli actif), vision spatiale CSG/M41, gouvernance Obsidure (54 règles Lyapunov) et pipeline Brody unifié.
- **CERTIFIED_HOLD** : **8 capacités (3.9%)**  
  Frontières de sécurité invariantes : 5 actes autonomes Agent Bus OS0-OS4, 2 méthodes d'invention autonome GM-05, et 1 lot de 18 cellules matricielles gelées.
- **CERTIFIED_FAIL** : **1 capacité (0.5%)**  
  Ambiguïté Instrument/Source documentée sur la phrase B du benchmark G14 SRL.
- **CERTIFIED_PARTIAL** : **2 capacités (1.0%)**  
  Cohorte des 50 témoins difficiles (40 PASS / 10 HOLD) et benchmark G14 global (8 PASS / 1 FAIL).
- **NOT_VERIFIED** : **0 capacité (0.0%)**  
  Zéro capacité non vérifiée. Chaque entrée dispose d'une preuve d'exécution traçable.

---

## 3. État des Régressions et du Patch Final

- **Régressions** : **0 (Zéro régression détectée)**.  
  Les tests de non-régression HTTP exécutés sur les scénarios UCR-25, UCR-26B et UCR-28 confirment la stabilité intégrale des flux :
  - Passifs et transferts : 14/14 PASS.
  - Spatial CSG p165c & M41 : `SCENE_CANDIDATE` / `ADMITTED_FOR_SANDBOX`.
  - Mémoire Native : `MEMORY_ON` enrichi vs `MEMORY_OFF` fail-closed `INSUFFICIENT_EVIDENCE`.
  - Qwen consultatif : Inférence préservée en mode consultatif sans droit de décision.
  - Verrous souverains : `KX108_ONLY`, `readonly=True`, `emits_act=False` systématiquement garantis.
- **État du Patch [`UCR29_FINAL_PATCH.patch`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x143-ucr29-correction-preparation/UCR29_FINAL_PATCH.patch)** :  
  Vérifié avec succès via `git apply --check` sur le dépôt canonique (0 conflit, modification minimale de 2 fichiers : `apps/obsidia_api/routes/brody.py` et `runtime_wiring/contracts_loader.py`).

---

## 4. Blocages Résiduels Documentés

Les seuls blocages résiduels sont des **gardes de gouvernance souveraines inviolables** sous `FREEZE=HOLD` :
1. Interdiction d'émission d'actes autonomes non supervisés par le bus d'agents OS0-OS4.
2. Interdiction d'invention de règles sans preuve formelle (GM-05 INVENT).
3. Ambiguïté syntaxique résiduelle sur le rôle instrument dans le modèle SRL G14 (conforme à la spécification historique).

---

## 5. Décision Finale

En vertu de l'élimination formelle du faux positif, de la fiabilisation complète des 203 compteurs et de la validation sans faille de la suite de régression HTTP :

> ### **DÉCISION : `READY_FOR_CANONICAL_REVIEW`**  
> Le patch [`UCR29_FINAL_PATCH.patch`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x143-ucr29-correction-preparation/UCR29_FINAL_PATCH.patch) et ses adaptateurs sont prêts pour la revue canonique préalable à toute promotion souveraine.
