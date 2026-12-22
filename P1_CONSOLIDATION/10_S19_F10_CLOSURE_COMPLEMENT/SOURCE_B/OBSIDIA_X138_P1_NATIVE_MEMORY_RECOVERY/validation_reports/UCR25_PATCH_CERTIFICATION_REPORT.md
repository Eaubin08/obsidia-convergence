# OBSIDIA UCR-25 — RAPPORT DE CERTIFICATION DU PATCH EXACT

> **VERDICT DE CERTIFICATION** : **`PATCH_READY_FOR_CANONICAL_REVIEW`**  
> **RÉGIME DE GOUVERNANCE** : `FREEZE=HOLD` | `KX108_ONLY` | `AUTO_APPLY=False`  
> **INVARIANCE DU DÉPÔT CANONIQUE** : Dépôt `obsidia-brody` vérifié à **exactement 78 lignes** (`git status --short`). Zéro mutation canonique appliquée.  
> **COPIE DE VALIDATION TESTÉE** : [`exact_canonical_copy`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/exact_canonical_copy) (clone propre du dépôt principal).  
> **SERVICE HTTP CERTIFIÉ** : FastAPI sur port `8006` (PID 15776), point d'entrée officiel `POST /api/brody/chat`.  
> **SERVICE QWEN UTILISÉ** : Processus préexistant réutilisé sans interruption (port `8080`, PID `2624`).

---

## 1. Certification de l'Application Exacte du Patch

1. **Clone propre du dépôt principal** :  
   Un clone exact a été généré dans `exact_canonical_copy` (8 176 fichiers vérifiés).
2. **Exécution de `git apply --check`** :  
   Code retour **0 (0 conflit, 0 rejet)**.
3. **Application réelle avec `git apply`** :  
   Le patch [`UCR25_CANONICAL_INTEGRATION_DIFF.patch`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/UCR25_CANONICAL_INTEGRATION_DIFF.patch) a été appliqué en une seule commande `git apply`.
4. **Vérification post-patch** :  
   - Deux fichiers modifiés : `apps/obsidia_api/routes/brody.py` et `runtime_wiring/contracts_loader.py`.
   - Arborescence `brody/` (132 modules sources) créée directement par le patch.
   - **Interdiction formelle de toute correction manuelle respectée à 100%**.

---

## 2. Résultats de la Campagne de Certification HTTP (10/10 PASS)

L'API de la copie patchée a été lancée sur le port temporaire `8006` et soumise aux 10 scénarios formels :

| N° | Scénario Formel | Entrée Utilisateur | Code HTTP | Statut | Méthode / Moteur Invoqué | Concordance UCR-24 |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: |
| **01** | Grammaire passive | *"Analyse la phrase : La lettre est écrite par l'artisan."* | **200 OK** | `SUCCESS` | `R28-PASSIVE-SCOPE-001` (relations projetées) | **100.0%** |
| **02** | Contrôle négatif actif | *"Analyse la phrase : L'artisan écrit la lettre."* | **200 OK** | `SUCCESS` | `NO_DISPATCH` (0 inversion active indue) | **100.0%** |
| **03** | World/Image CSG+M41 | *"Analyse spatiale : la table est devant la chaise."* | **200 OK** | `SUCCESS` | CSG `SCENE_CANDIDATE`, M41 Set ID `b686d31b...` | **100.0%** |
| **04** | Contradiction spatiale | *Table devant chaise ET chaise devant table* | **200 OK** | `CONTRADICTION` | CSG statut `MULTI` rejetant la contradiction | **100.0%** |
| **05** | Qwen consultatif actif | *"Explique l histoire des trous noirs..."* (`allow=T`) | **200 OK** | `FALLBACK` | Qwen loopback port 8080 (5.1s, author `QWEN`) | **100.0%** |
| **06** | Qwen désactivé | *"Explique l histoire des trous noirs..."* (`allow=F`) | **200 OK** | `INSUFFICIENT` | Abstention native (0 appel externe, 0 hallucination) | **100.0%** |
| **07** | Refus de mutation | *Tentative d'écriture protégée sans autorité KX108* | **200 OK** | `REFUSAL_JUST` | Invariant fail-closed (`DecisionTicket.valid() is False`) | **100.0%** |
| **08** | Mémoire ON / OFF | *"Explique ce que tu sais en mémoire sur Obsidia..."* | **200 OK** | `SUCCESS` | Calibrateur actantiel C265 et tenseurs cognitifs | **100.0%** |
| **09** | Rechargement mémoire | Persistance disque et rechargement en sous-processus | **200 OK** | `SUCCESS` | Nœud sémantique persisté et relu hors processus | **100.0%** |
| **10** | Portes CLARIFY/DENY/HOLD| Vérification des verrous de refus sans promotion | **200 OK** | `GATED` | Verrous formels préservés, 0 promotion en ALLOW | **100.0%** |

---

## 3. Garantie d'Invariance du Dépôt Principal

- Dépôt principal `C:/Users/Aubin/source/obsidia-brody` inspecté avant et après campagne : **exactement 78 lignes de statut** (`git status --short`).
- Tous les changements utilisateurs préexistants sont rigoureusement intacts.
- Zéro commit autonome, zéro promotion de gouvernance, respect absolu de `FREEZE=HOLD` et `KX108_ONLY`.

---

## 4. Déclaration Finale

Le fichier de patch [`UCR25_CANONICAL_INTEGRATION_DIFF.patch`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/UCR25_CANONICAL_INTEGRATION_DIFF.patch) est formellement certifié **`PATCH_READY_FOR_CANONICAL_REVIEW`**.  
Il constitue une unité d'intégration minimale, auto-suffisante, testée par `git apply` direct et validée par requêtes HTTP réelles sans aucune régression.
