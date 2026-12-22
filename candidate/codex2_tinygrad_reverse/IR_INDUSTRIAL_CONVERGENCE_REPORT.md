# Convergence industrielle Codex 2

Campaign status: `MULTI_LAW_MULTISTAGE_NATIVE_REUSE_QUALIFIED`. Laws: 6; profiles: 6.

Six bounded Tinygrad laws are selected and transferred through the candidate IR V2 route to MLIR/LLVM/WASM. A separate Tinygrad 0.14.0 UOp.simplify probe set contains 15 operation/dtype fixtures, with 11 structural graph changes and 4 unchanged fixtures. Bitwise correspondences remain native-recognized unqualified mappings, and none of these profiles promotes a universal law.

The MLIR 18.1.3 and LLVM 18.1.3 corpus has 11 typed functions across integer arithmetic, signed division/remainder, bitwise operations, signed comparison and two-variable addition. Parse, verify, canonicalize, LLVM dialect conversion, LLVM assembly, InstCombine verify-each and optimized bitcode reassembly passed. Canonicalization outcomes are fixture observations; no generated module was executed and no behavioral theorem is claimed. Native text/bitcode artifacts and commands are retained with hashes.

Lean generated Int-expression equality obligations from extracted candidate-IR ASTs, and four width-parametric BitVec lemmas compile under Lean 4.36.0 with warnings-as-errors. The BitVec `#print axioms` output is preserved; `propext`/`Quot.sound` dependencies are reported as-is. Theorems prove Lean library/model properties, not Tinygrad, MLIR, LLVM or WASM runtime equivalence.

MLIR 18.1.3 is available at the versioned paths confirmed by the founder and is functionally exercised. The WAT-to-WASM roundtrip validates structure. Section comparison found that WABT removes the custom `name` and `target_features` sections in these fixtures; core sections, including the code payload, are checked separately. WAT instructions are reconstructed into candidate graphs with native operations left unqualified. The recovered mathematical result is x; x+0 and x*1 are possible antecedents, not claimed source history.

Each profile preserves its UOp and candidate-IR graphs, expressions, MLIR source/canonical/lowered forms, LLVM IR and optimized IR, bitcode, object, WASM/WAT, rebuilt WASM, WABT objdump, command log and SHA256 manifest. The audited Codex 1 common envelope was used for a loss-aware candidate serialization; semantic cross-Codex composition remains OPEN.

The native Tinygrad PatternMatcher was actively exercised on 189 patterns: 189 generated witnesses match UPat, 71 callbacks were attributed in the complete matcher, and 146 graph rewrites were observed. 0 patterns failed to get a witness within budget; 26 complete matcher attempts refused or failed and remain individually listed. MLIR strict-extraction countertests: 5/5. The Codex 1 constraint pack was rechecked read-only at SHA-256 d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920 and its predicates were replayed with the existing Codex 2 evaluator. Remaining: BUFFER/STACK semantics, LLVM poison/undef/nuw/nsw, wider MLIR dialects and semantic lifting through Ghidra/P-code/VEX remain open. No generated program was executed.


## Capitalisation mathematique executable et formation partagee

Le normaliseur sparse represente le polynome nul de maniere canonique par la map vide; les cinq contre-exemples historiques du zero sont resolus. Le corpus donne 18 observations egales dans le modele polynomial candidat sur Z, regroupees en 15 paires types. Lean 4.36.0 a prouve 0 egalites generees depuis les AST extraits; axiomes inspectes: 0. Ces preuves portent sur le modele Int uniquement, pas sur la semantique native Tinygrad ni sur un transfert industriel.

Le moteur JSON Schema Codex 1 verifie en lecture seule (SHA-256 9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7) a genere et valide 1861 plans de formation avant construction UOp. Les schemas expriment les choix operation/type/arite propres a UPat; aucune cardinalite ou contrainte applicative D-Bus n'est transplantee. Tinygrad a ensuite valide 163 temoins par ses APIs natives.

Les classes Z sont maintenant consommees par le normaliseur et capitalisees dans l'index du registre IR existant. Aucun nouveau transfert natif n'est selectionne; les six profils historiques sont preserves. Les operations Bool, bitwise, conversion et domaines natifs non interpretes restent explicitement ouverts.
