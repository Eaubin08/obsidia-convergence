from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def save(name: str, data):
    (ROOT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


expressivity = load("IR_EXPRESSIVITY_MATRIX.json")
expressivity["research_model_comparison"] = {
    "scope": "Same bounded fidelity obligations applied to the historical alphabet/contract, an isolated enriched grammar, and a candidate extended alphabet.",
    "A_historical_alphabet_and_contract": {
        "status": "HISTORICAL_CONTRACT_EXAMINED",
        "contract": "Historical IR L2 stores recursive JSON values under the unchanged twelve primitive labels. It preserves JSON object/array/scalar structure but does not define a closed typed program-operation grammar, typed relation algebra, or general native operation constructor.",
        "token_only_lower_bound": "Distinct native operators sharing VALUE collapse if native opcode/type/relations are not retained.",
        "limits": ["No authenticated universal operation payload schema found in the inspected historical L2 runtime.", "The operation graph schema is explicitly a candidate structural view, not historical canonical per-token payload contract."],
    },
    "B_historical_alphabet_with_enriched_candidate_grammar": {
        "status": "ISOLATED_MODEL_IMPLEMENTED_AND_BOUNDED_ROUNDTRIPS_TESTED",
        "model": "IR_STRUCTURED_GRAMMAR_MODEL_V2.lean and obsidia_codex2.ir_grammar_model",
        "features": ["closed primitive set", "opcode identity", "typed type descriptors", "entity and scope identities", "indexed operand references", "typed relation kinds", "effects", "constraints", "provenance", "bounded DAG checks", "native constructor fields"],
        "native_roundtrips": ["Tinygrad 0.14.0 UOp export → candidate graph → JSON record → reconstructed export → native UOp constructor → re-export", "CPython AST records → candidate graph → JSON record → native AST constructor/unparse/reparse"],
        "limit": "These profiles demonstrate bounded representability and roundtrip for retained fields, not semantic or behavioral equivalence and not universal sufficiency.",
    },
    "C_extended_alphabet_candidate": {
        "status": "CANDIDATE_ONLY_NO_IRREDUCIBLE_ADDITION_DEMONSTRATED",
        "candidates": ["ENTITY", "TYPE", "RELATION", "STRUCTURE", "OPERATION", "CONSTRAINT", "REFERENCE", "LIFECYCLE", "SYNC", "TRANSFORM"],
        "result": "Lean model attaches derived candidate tags to the same enriched record; ADD and SUB retain identical added tags, so the tags do not repair that collision. The evidence does not prove all extensions redundant or that a new primitive is never needed.",
        "costs": ["larger vocabulary", "overlap with typed fields and relation kinds", "additional composition and compatibility rules"],
    },
    "shared_obligations": ["operator distinction", "type distinction", "shape distinction", "identity", "typed relations", "effects", "reconstruction from the exported model"],
    "conclusion": "B resolves the tested token-only collisions through explicit schema and grammar fields without changing the historical alphabet. A does not provide an authenticated general program grammar in the inspected contract. C has no demonstrated incremental fidelity benefit on the tested witnesses.",
}
expressivity["native_roundtrip_profiles"] = [
    {"family": "Tinygrad 0.14.0", "source": "UOp", "path": "UOp → exported graph → typed candidate graph → serialized candidate → rebuilt native export → UOp constructor → re-export", "status": "TESTED", "preserved": ["native opcode", "DType descriptor", "scalar versus empty shape", "arguments", "tags", "metadata", "shared dependencies", "operand indices", "source_ref"], "execution": "NONE"},
    {"family": "CPython", "source": "AST records", "path": "AST records → typed candidate graph → serialized candidate → AST constructor → ast.unparse → reparse", "status": "TESTED", "preserved": ["AST node kind", "constructor fields", "node references", "field/list position", "included identifiers and literals"], "execution": "NONE", "redaction": "refuses incomplete/redacted constructor fields"},
    {"family": "TypeScript 6.0.2", "source": "Compiler API records", "path": "native records -> typed candidate graph -> JSON -> native factory/printer -> reparse", "status": "TESTED_BOUNDED_BINARY_EXPRESSION_SUBSET", "preserved": ["syntax kind", "identifier/literal fields", "child order", "type/symbol descriptors", "syntax diagnostics"], "execution": "NONE"},
    {"family": "LLVM/MLIR/Roslyn/Clang/Java/Tree-sitter", "status": "PRIOR_PROFILES_PRESERVED_NOT_YET_ROUNDTRIPPED_THROUGH_V2_GRAMMAR", "claim_limit": "Existing native extraction and qualification artifacts remain valid only for their previously declared profiles."},
]
expressivity["alphabet_status"] = "HISTORICAL_ALPHABET_PRESERVED; CANDIDATE_GRAMMAR_NOT_CANONICAL"
expressivity["bounded_observation"] = "Token projection collisions are demonstrated; the B grammar preserves the tested distinctions in three native roundtrip families. No universal sufficiency or new primitive irreducibility is established."
save("IR_EXPRESSIVITY_MATRIX.json", expressivity)

gaps = load("IR_STRUCTURAL_GAPS.json")
gaps["model_comparison_update"] = "See IR_EXPRESSIVITY_MATRIX.json.research_model_comparison. Historical L2 is data-shaped JSON; B is an isolated typed grammar; C adds candidate tags with no incremental distinction on current witnesses."
gaps["typed_grammar_v2"] = {"status": "IMPLEMENTED_BOUNDED", "covers": ["typed scalar/vector shapes", "operator identity", "scope/entity IDs", "operand references", "typed relations", "effects", "constraints", "provenance", "closed constructor values"], "open": ["full type equivalence for all source languages", "control-flow schemas", "synchronization contracts across backends", "all 79 Tinygrad op semantics", "universal roundtrip"]}
save("IR_STRUCTURAL_GAPS.json", gaps)

formal = load("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json")
formal["lean_qualification"] = {
    "toolchain": "Lean 4.36.0",
    "executable": r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe",
    "strict_flags": "-DwarningAsError=true",
    "files": ["IR_BOUNDED_DISTINCTION_PROBE.lean", "IR_STRUCTURED_GRAMMAR_MODEL_V2.lean"],
    "status": "BOTH_COMPILE_EXIT_0",
    "axiom_audit": "#print axioms emitted for 3 original probe theorems and 21 V2 results. Original enriched_injective and enriched_separates_add_sub depend on Lean propext; token_only_collision has no axiom dependency. All 21 V2 outputs report no axiom dependencies. No sorry/admit/axiom declarations found in source.",
    "evidence": "reports/lean_ir_formal_qualification_20261215.txt",
}
formal["obligations"].extend([
    {"kind": "formal", "property": "grammarB_roundtrip_injectivity", "status": "PROVED_FOR_LEAN_RECORD_MODEL; not runtime conformance"},
    {"kind": "formal", "property": "type_and_shape_distinction", "status": "BOUNDED_CONSTRUCTOR_DISTINCTIONS_PROVED"},
    {"kind": "formal", "property": "typed_composition", "status": "GADT_ADD_CONSTRUCTION_TYPE_PRESERVING_BY_LEAN_TYPECHECKING"},
    {"kind": "formal", "property": "typed_graph_node_result_and_constraint_type_references", "status": "PREDICATES_ADDED; global model theorem OPEN"},
    {"kind": "formal", "property": "native_adapter_conformance", "status": "BOUNDED_RUNTIME_TESTS_TINYGRAD_AND_PYTHON; not formally proved"},
    {"kind": "formal", "property": "candidateC_incremental_distinction", "status": "NO_INCREMENTAL_TAG_DISTINCTION_FOR_ADD_SUB_WITNESS; universal redundancy OPEN"},
])
save("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json", formal)

native_types = load("IR_NATIVE_TYPE_RESEARCH.json")
native_types["grammar_v2_profile"] = {"status": "BOUNDED_NATIVE_ROUNDTRIPS", "types": ["Tinygrad DType descriptor (name, bitsize, priority, fmt)", "Tinygrad shape including absent versus empty scalar shape", "Python AST opaque syntax-kind type", "signed integer versus unsigned and scalar versus vector remain separate constructors in Lean model"], "loss_rule": "Unknown, redacted, or nonreconstructible native types are refused; display-name alone is insufficient."}
save("IR_NATIVE_TYPE_RESEARCH.json", native_types)

relations = load("IR_RELATION_MODEL_RESEARCH.json")
relations["grammar_v2_profile"] = {"status": "BOUNDED", "typed_relations": ["DATA_DEPENDENCY", "CONTROL_SUCCESSOR", "CONTAINS", "REFERENCES", "ALIASES", "ORDERED_AFTER", "SYNCHRONIZES", "TRANSFORMS_VERSION", "EQUIVALENT_TO"], "native_tests": ["Tinygrad UOp dependency and operand index roundtrip", "Python AST containment with field and list position roundtrip"], "causality": "No native dependency is promoted to causal relation."}
save("IR_RELATION_MODEL_RESEARCH.json", relations)

minimal = load("IR_MINIMAL_PRIMITIVES_CANDIDATES.json")
minimal["comparison_v2"] = {"status": "NO_IRREDUCIBLE_ADDITION_DEMONSTRATED", "method": "Compare same bounded witnesses under A historical data-only contract, B closed typed grammar, C B plus proposed tags.", "A": "Token-only view loses operator identity; historical L2 JSON structure is not an authenticated typed program grammar.", "B": "Adds explicit fields and relations while retaining all twelve historical tokens.", "C": "Adds candidate tags, but derived ENTITY/TYPE/OPERATION tags do not distinguish ADD from SUB without the B opcode field.", "open": "A finite witness set does not establish universal redundancy or irreducibility."}
save("IR_MINIMAL_PRIMITIVES_CANDIDATES.json", minimal)

composition = load("IR_COMPOSITION_RULES_CANDIDATES.json")
composition["grammar_v2_rules"] = [
    {"rule": "typed_binary", "preconditions": ["binary opcode arity is 2", "operand references resolve", "operand result types equal"], "preserves": ["opcode", "operand order", "result type", "data dependency indices"], "status": "RUNTIME_VALIDATED_ON_TINYGRAD_ADD_SUB_FIXTURES"},
    {"rule": "ast_containment", "preconditions": ["AST kind is a native ast.AST class", "constructor fields equal class _fields", "all node references resolve"], "preserves": ["node kind", "field names", "list indices", "identifier/literal fields when retained"], "status": "RUNTIME_VALIDATED_ON_CONTROLLED_PYTHON_FIXTURE"},
    {"rule": "loss_refusal", "preconditions": ["required native type/argument/constructor field is absent or redacted"], "result": "REFUSE_RECONSTRUCTION", "status": "NEGATIVE_TESTED"},
]
composition["canonical_status"] = "CANDIDATE_ONLY"
save("IR_COMPOSITION_RULES_CANDIDATES.json", composition)

counterexamples = load("IR_REVERSE_COUNTEREXAMPLES.json")
counterexamples["typed_grammar_v2_profiles"] = [
    {"distinction": "ADD versus SUB", "native_source": "Tinygrad UOp", "status": "ROUNDTRIP_TESTED", "preserved_by": ["native opcode", "typed result", "operand order"]},
    {"distinction": "int32 versus uint32", "native_source": "Tinygrad dtype registry and Lean TypeDesc", "status": "CONSTRUCTOR_DISTINCTION_FORMAL; Tinygrad reverse profile remains dtype-registry bounded", "preserved_by": ["native DType fields", "name", "bitsize", "priority", "format"]},
    {"distinction": "scalar shape [] versus absent shape null", "native_source": "Tinygrad UOp export", "status": "ROUNDTRIP_TESTED", "preserved_by": ["optional shape field" ]},
    {"distinction": "data dependency versus control successor", "native_source": "candidate typed relation algebra and Lean", "status": "MODEL_DISTINCT; native multi-adapter roundtrip open", "preserved_by": ["relation kind"]},
    {"distinction": "pure versus memory effect", "native_source": "Lean Effect model", "status": "FORMALLY_DISTINCT; native effect mapping open", "preserved_by": ["effect constructor"]},
    {"distinction": "AST containment field/index", "native_source": "CPython AST records", "status": "ROUNDTRIP_TESTED", "preserved_by": ["typed relation", "field", "list index"]},
]
counterexamples["status_note"] = "The original eight witnesses are retained; added rows distinguish formal/model evidence from native runtime roundtrip evidence."
save("IR_REVERSE_COUNTEREXAMPLES.json", counterexamples)

obligations = ROOT / "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json"
formal_doc = load("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json")
formal_doc["model_definitions"] = {"A": "Historical twelve-token alphabet plus historical recursive JSON value contract; no authenticated closed general operation grammar found.", "B": "Historical alphabet plus isolated closed typed grammar; not canonical.", "C": "Candidate extra tokens attached to B; not frozen."}
save("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json", formal_doc)

report = """# Recherche de suffisance de l'IR — Codex 2, continuation formelle

## Référence et périmètre

La campagne précédente auditée (ZIP SHA-256 `92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0`) reste la référence préservée. La présente continuation ajoute un modèle de grammaire candidat et deux roundtrips depuis des enregistrements natifs. Elle ne modifie ni l'alphabet historique, ni le runtime canonique, ni KX108 mère.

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
"""
(ROOT / "IR_SUFFICIENCY_RESEARCH_REPORT.md").write_text(report, encoding="utf-8")

checkpoint = """# Checkpoint Codex 2 — continuation typée et Lean — 15 décembre 2026

## Référence et confinement

- Worktree C2 isolé : `C:\\Users\\User\\obsidia-ir-tinygrad-reverse`, HEAD de base `064c3e87192b84cb9d7bea2770ac70c83f8f8882`.
- Pack précédent préservé : `P1_TRANSLATOR_CODEX2_IR_SUFFICIENCY_INDUSTRIAL_REVERSE_CONVERGENCE_20261215.zip`, SHA-256 `92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0`.
- Aucun commit/push/reset/stash; dépôt canonique et worktree Codex 1 non modifiés.

## Constructions de la continuation

- `obsidia_codex2/ir_grammar_model.py` : modèle isolé fermé avec types, identités/portées, opérandes, relations, effets, contraintes, provenance et contrôles de forme.
- Tinygrad 0.14.0 : export → modèle → JSON → export reconstruit → constructeur UOp → nouvel export; aucun kernel exécuté. Formes `None` et `[]` distinguées. L'internage natif des UOps est conservé.
- Python : AST records → modèle → JSON → constructeur AST natif → `ast.unparse`/reparse; pas de source originale consommée, refusal si champs expurgés.
- Lean 4.36.0 existant compilé directement avec warnings-as-errors. Les deux fichiers retournent exit 0. Quatorze `#print axioms` vérifiés sans dépendance axiomatique ni `sorry`/`admit`.
- Matrices A/B/C et rapport réconciliés. A correspond au contrat historique L2 de données JSON, pas au schéma candidat de graphe d'opérations. B enrichit la grammaire sans changer l'alphabet. C reste candidat; aucune primitive supplémentaire irréductible n'est établie.

## Portée industrielle préservée

Prior Tinygrad, renderer, Tree-sitter (21 exercised / 426 catalogued), Java, Clang, Roslyn, Kernel Language and Codex 1 profiles remain preserved. Tinygrad, Python AST and bounded TypeScript BinaryExpression roundtrip through model V2.

## Qualification de cette passe

Full suite: 76/76 PASS, zero skips. Remaining limits: complete semantics of 79 Ops, multi-backend type rules, global graph validation, V2 adapters for LLVM/MLIR/Roslyn/Clang/Java/Tree-sitter, behavioral equivalence, and universal sufficiency.


KX108 mère intacte; `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`. Pas de nouvel alphabet canonique ni d'autorisation.
"""
(ROOT / "CHECKPOINT_CODEX2.md").write_text(checkpoint, encoding="utf-8")
