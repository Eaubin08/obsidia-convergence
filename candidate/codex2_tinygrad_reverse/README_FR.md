# Codex 2 — acquisition industrielle et transfert des lois

## État de cette continuation

Worktree isolé : `C:\Users\User\obsidia-ir-tinygrad-reverse`  
HEAD de référence : `064c3e87192b84cb9d7bea2770ac70c83f8f8882`  
Pack de référence préservé : `P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_TRANSFER_20261215.zip`  
SHA-256 : `6a463e66ce7392b6ccef98b17759cfcde4922b6c767d00ebeab3f80aa906af1c`

Aucun changement canonique, Codex 1 ou KX108 mère; aucun commit, push, reset ou stash. L’alphabet historique reste préservé. `KX108_ONLY`, `FREEZE=HOLD` et `RELEASE=HOLD` restent inchangés.

## PatternMatcher Tinygrad activé

Tinygrad 0.14.0 expose 189 motifs. Le générateur borné a construit 187 témoins qui correspondent aux motifs natifs. L’instrumentation en mémoire attribue 70 callbacks dans le matcher complet, observe 62 callbacks retournant une valeur et 126 changements de graphe par `graph_rewrite`. Deux motifs n’ont pas reçu de témoin sous le budget. Les refus, erreurs et limites restent détaillés par profil. Le wheel Tinygrad n’a pas été modifié.

Ces résultats sont des observations bornées sur des témoins précis, pas 189 lois sémantiques. Les callbacks, la sélection par le matcher et le changement de graphe sont comptés séparément. Voir `IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json`, `IR_NATIVE_PATTERN_WITNESS_GENERATION.json` et `IR_NATIVE_REWRITE_ATTRIBUTION_RESULTS.json`.

## Extraction MLIR et expressions communes

L’extracteur n’accepte qu’un fragment du printer générique lié par SHA-256 à une sortie vérifiée par `mlir-opt --verify-each`. Il contrôle les signatures, arguments, opérandes SSA, types, résultats, retour et consommation intégrale des opérations admises. Les cinq contre-tests de refus passent. L’extracteur reste un post-traitement borné d’une représentation MLIR vérifiée; il ne se présente pas comme un parser MLIR.

Les formes binaires, les applications, les UOps et les expressions MLIR sont converties vers les nœuds mathématiques candidats déjà utilisés par le projet. Annotations, domaines, identités, effets et provenance sont préservés ou signalés comme inconnus. Les 26 paires historiques restent des observations, sans promotion automatique en lois générales.

## Six transferts bornés

Le registre existant sélectionne six profils Tinygrad; la sélection est consommée par le chemin industriel :

- `x + 0 → x`
- `x * 1 → x`
- `x * 0 → 0`
- `x AND 0 → 0`
- `x OR 0 → x`
- `x XOR 0 → x`

Chaque profil passe par l’IR candidat V2, MLIR 18.1.3, LLVM 18.1.3, wasm32/WABT et Reverse WAT. Les sources, résultats, validations, commandes et empreintes des artefacts sont conservés. Aucun programme généré n’a été exécuté. Les profils bitwise ne qualifient pas une sémantique générale hors de ces contrats.

## Lean et Codex 1

Quatre théorèmes BitVec paramétrés par largeur réutilisent les résultats de la bibliothèque Lean 4.36.0 : `and_zero`, `or_zero`, `xor_zero` et `mul_zero`. Ils compilent avec warnings-as-errors et sans `sorryAx`; leurs dépendances axiomatiques sont inscrites dans `IR_BITVECTOR_FORMAL_QUALIFICATION.json`. Cela ne démontre pas à lui seul la conformité des moteurs industriels.

Le pack Codex 1 des contraintes a été consulté en lecture seule après vérification de son SHA-256, du CRC et de ses 44 entrées de manifeste. Le raccordement réutilise le prédicat Codex 2 existant pour des cas bornés de satisfaisabilité, cardinalité et relation. La composition sémantique récursive générale reste ouverte. Le worktree Codex 1 n’a pas été modifié.

## Qualification et limites

Le JUnit contient 139 cas PASS, zéro échec, zéro erreur et zéro skip. Deux motifs n’ont pas reçu de témoin sous le budget; les callbacks ou profils non qualifiés restent explicitement séparés. Les effets Tinygrad non compris, les dialectes MLIR non étudiés, les sémantiques LLVM poison/undef/nsw/nuw, Ghidra/P-code/VEX et le lifting sémantique ELF restent ouverts. La couverture est celle des fixtures présentes, pas une couverture universelle.

## Rejeu

```powershell
.\.venv\Scripts\python.exe .\run_tests.py
.\.venv\Scripts\python.exe .\qualification\build_foundational_research.py
.\.venv\Scripts\python.exe .\build_artifacts.py
.\.venv\Scripts\python.exe .\verify_pack.py
```

## Ajouts de cette continuation

Ce delta corrige la validation vide et l'integrite des observations, controle la satisfaisabilite et les valeurs effectives des types, extrait recursivement les motifs Tinygrad, et explore 27 operations du callback natif. La synthese d'expressions reste bornee et candidate. Voir les rapports IR_* adjacents. Un rejeu local n'est pas une attestation independante.

## Acquisition active des contraintes natives

- Tinygrad 0.14.0: 189/189 temoins passent UPat; les deux motifs CMPNE a captures liees sont maintenant construits.
- Rejeu: 69 callbacks attribues; 144 graph rewrites instrumentes; 29 refus/echecs restent analyses.
- Changements sans callback cible attribue: 82. Les transitions restent sans attribution forcee.
- Extractions dans le fragment mathematique ferme: 37/144 graphes changes. Aucune nouvelle loi generale n'est promue.
- Le registre existant indexe les observations. L'anti-unification Codex 1 est chargee depuis une archive verifiee en lecture seule et ne qualifie que des formes structurelles.

## Capitalisation typee et convergence generative

Les projections actives conservent les types Tinygrad par noeud et distinguent identites de descripteurs et identites memoire. Les 37 projections se regroupent en 25 couples syntaxiques et 26 couples types; les provenances sont conservees. Les equations polynomiales sont candidates sur Z et ne qualifient pas les runtimes natifs. L'archive Codex 1 est verifiee avant generation, mais sa cardinalite de tableaux JSON/XML n'a pas de correspondance directe avec l'arite UPat; aucune contrainte incompatible n'est appliquee. Aucun nouveau transfert n'est promu.
