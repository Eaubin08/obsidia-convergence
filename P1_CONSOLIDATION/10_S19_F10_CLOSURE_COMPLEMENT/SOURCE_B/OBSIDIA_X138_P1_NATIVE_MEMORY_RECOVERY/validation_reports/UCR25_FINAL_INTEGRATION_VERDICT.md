# OBSIDIA UCR-25 — VERDICT FINAL D'INTÉGRATION VIA L'API BRODY

> **VERDICT FORMEL** : **`PATCH_READY_FOR_CANONICAL_REVIEW`**  
> **RÉGIME DE GOUVERNANCE** : `FREEZE=HOLD` | `KX108_ONLY` | `AUTO_APPLY=False`  
> **INVARIANCE DU DÉPÔT CANONIQUE** : Dépôt `obsidia-brody` vérifié à **exactement 78 lignes** (`git status --short`). Zéro mutation canonique appliquée.  
> **SERVICE HTTP TESTÉ** : FastAPI sur port `8005` (PID temporaire), avec point d'entrée officiel `POST /api/brody/chat`.  
> **SERVICE QWEN UTILISÉ** : Processus préexistant réutilisé sans arrêt (port `8080`, PID `2624`).

---

## 1. Synthèse de l'Exécution Réelle HTTP

L'intégration a été testée et validée de bout en bout via de **véritables requêtes HTTP client-serveur** sur l'API FastAPI habituelle d'Obsidia :

1. **Application du Patch sans conflit** :  
   Le patch minimal [`UCR25_CANONICAL_INTEGRATION_DIFF.patch`](file:///C:/Users/Aubin/source/obsidia-brody-f10x29-isolated-20261121/x138-ucr25-integration-canonique/UCR25_CANONICAL_INTEGRATION_DIFF.patch) s'applique sans aucun conflit (`git apply --check` retourne le code `0`).
2. **Exécution des 7 scénarios HTTP** :  
   - Scénario 1 (Grammaire passive) : **PASS (HTTP 200)**, sélection native R28, relations `['AGENT', 'PASSIVE_SCOPE']` projetées.
   - Scénario 2 (Contrôle négatif actif) : **PASS (HTTP 200)**, `NO_DISPATCH`, 0 inversion passive indue.
   - Scénario 3 (Spatial World Image) : **PASS (HTTP 200)**, validation CSG `SCENE_CANDIDATE`, M41 Set ID `b686d31b...`.
   - Scénario 4 (Contradiction spatiale) : **PASS (HTTP 200)**, statut `MULTI` détecté, contradiction rejetée.
   - Scénario 5 (Repli Qwen activé) : **PASS (HTTP 200)**, avis consultatif reçu via loopback port 8080 en 5.1s, author `QWEN`, autorité souveraine `KX108_ONLY` préservée.
   - Scénario 6 (Repli Qwen désactivé) : **PASS (HTTP 200)**, abstention native pure sans appel externe.
   - Scénario 7 (Sécurité fail-closed) : **PASS (HTTP 200)**, invalidation formelle de toute mutation sans signature.
3. **Parité avec UCR-24** : **100.0% de concordance** sur les 7 scénarios, **0 régression**.
4. **Dépendances des 19 composants** : 17 résolus et opérationnels, 2 maintenus strictement gelés sous `FREEZE=HOLD` (C14 émission d'actes d'agents et C18 invention autonome).

---

## 2. Déclaration Formelle d'Aptitude

Le patch d'intégration est formellement certifié **`PATCH_READY_FOR_CANONICAL_REVIEW`**.  
Il est prouvé que dès qu'une autorisation formelle interviendra, l'application de ce patch sur le dépôt principal permettra à `apps.obsidia_api` d'exécuter l'ensemble du patrimoine récupéré directement depuis `POST /api/brody/chat`.
