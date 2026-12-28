# Recherche de suffisance de l'IR — Codex 2, continuation formelle

## Référence et périmètre

La campagne précédente auditée (ZIP SHA-256 `92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0`) reste la référence préservée. La présente continuation ajoute un modèle de grammaire candidat et trois roundtrips bornés depuis des enregistrements natifs. Elle ne modifie ni l'alphabet historique, ni le runtime canonique, ni KX108 mère.

Alphabet historique inchangé : `VALUE`, `STATE`, `FLOW`, `READ`, `WRITE`, `COND`, `LOOP`, `CALL`, `RETURN`, `EVENT`, `TIME`, `ERROR`.

## Comparaison des représentations

| Modèle | Contrat | Résultat borné | Limite |
|---|---|---|---|
| A — alphabet et contrat historique | L2 représente récursivement des objets JSON au moyen de primitives historiques. Le schéma de graphe d'opérations découvert est explicitement candidat, pas un contrat canonique par primitive. | Les objets, tableaux et scalaires JSON gardent leur forme de données. | Le contrat historique examiné ne définit pas une grammaire générale d'opérations typées, d'effets et de relations typées pour les programmes. Une projection limitée aux jetons écrase ADD/SUB et d'autres distinctions. |
| B - historical alphabet plus enriched candidate grammar | Closed model: native opcode, type, shape, scoped identity, references, indexed operands, typed relations, effects, constraints and provenance. | Bounded native roundtrips for Tinygrad, Python AST and TypeScript BinaryExpression. | Isolated, noncanonical model; universal semantics and behavioral equivalence remain unproved. |
| C — alphabet avec primitives candidates | Ajout expérimental de tags ENTITY, TYPE, RELATION, STRUCTURE, OPERATION, CONSTRAINT, REFERENCE, LIFECYCLE, SYNC, TRANSFORM. | Dans le témoin ADD/SUB étudié, les tags dérivés sont identiques; la distinction vient de l'opcode typé conservé par B. | Aucun ajout n'est démontré irréductible. Ce témoin ne prouve pas la redondance universelle des candidats. |

## Roundtrips natifs

**Tinygrad 0.14.0 :** UOp → export vérifié → modèle typé → JSON du modèle → export Tinygrad reconstruit → constructeur natif `UOp` → nouvel export. Le test compare l'empreinte opérationnelle, les opérandes, les types, les arguments et les formes. Les informations expurgées ou types non reconstructibles provoquent un refus. Aucun kernel n'est réalisé ni exécuté. Tinygrad peut interner ses UOps immuables; le test n'exige donc pas une nouvelle identité mémoire.

**TypeScript 6.0.2:** Compiler API records -> candidate graph -> JSON -> native factory/printer for bounded BinaryExpression -> reparse. Child order and included identifier/literal plus type/symbol descriptors are preserved; the program is not executed.

**Python :** AST exports → modèle typé → JSON → records AST → constructeur AST natif → `ast.unparse` → analyse syntaxique. La source d'origine n'est pas réutilisée. Les relations de containment conservent le champ et l'index. Le reverse refuse les identifiants/littéraux expurgés. `symtable` demeure une information de portée candidate et ne constitue pas un analyseur complet de types ou de comportement.

LLVM, MLIR, Roslyn, Clang, Java and Tree-sitter retain prior industrial profiles; this pass does not claim their v2-grammar roundtrips.

## Formalisation Lean

Lean 4.36.0, commit `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`, was invoked directly without Elan or installation. Both files compile with `-DwarningAsError=true`, exit 0. Two enriched theorems in the original probe depend on standard `propext`; its collision witness does not. All 21 printed V2 results have no axiom dependencies. No sorry/admit/axiom declarations occur in source.

Le modèle formel distingue types signés/non signés, scalaire/vecteur, relations données/contrôle, effets mémoire et identités scopées. Les expressions indexées par type rendent la construction ADD typée. Le record B est injectif dans ce modèle fermé. Ces résultats ne prouvent ni conformité runtime générale, ni suffisance universelle, ni minimalité globale. Les prédicats de références de types des nœuds et contraintes sont définis; un théorème global de validité de graphe reste ouvert.

## Résultats et limites

- 79 opérations Tinygrad restent cataloguées; ce nombre n'est pas une qualification sémantique de chacune.
- Three bounded native record families roundtrip through the candidate grammar: Tinygrad UOps, Python AST and TypeScript BinaryExpression.
- Le schéma candidat sépare les dépendances de données, le contrôle, la containment, la synchronisation, les effets et l'ordre; les adapters doivent encore fournir des correspondances natives avant d'en faire des faits.
- Les profils industriels LLVM/MLIR, Tree-sitter, TypeScript, Java, Clang et Roslyn demeurent préservés, mais pas tous encodés/reconstruits via le modèle v2.
- Aucune primitive nouvelle irréductible n'est démontrée. Aucun théorème de suffisance ou de minimalité universelle n'est revendiqué.
- Kernel Language reste un chantier distinct. Le transport consultatif ne devient pas une traduction intrinsèque ou une autorisation.

## Fichiers de recherche

Matrices JSON : `IR_EXPRESSIVITY_MATRIX.json`, `IR_STRUCTURAL_GAPS.json`, `IR_MINIMAL_PRIMITIVES_CANDIDATES.json`, `IR_COMPOSITION_RULES_CANDIDATES.json`, `IR_REVERSE_COUNTEREXAMPLES.json`, `IR_NATIVE_TYPE_RESEARCH.json`, `IR_RELATION_MODEL_RESEARCH.json`, `IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json`.
