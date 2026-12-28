# Codex 2 — generic law acquisition continuation

The live active corpus supplied **37** closed expression observations, grouped into **26** distinct expression-pair/model classes. Exact polynomial normalization reported 19 observation equalities on mathematical Int; four finite Bool callback equalities were exhaustively checked; 10 BitVec results remain boundary-bounded; 4 candidates remain uninterpreted or width-ambiguous.

Generic obligations were generated from those ASTs: 23 Lean 4.36 obligations compiled, each with `#print axioms`. This proves the modeled expression obligations only, not Tinygrad/LLVM/WASM conformance.

The shared recursive emitter generated and MLIR 18.1.3 structurally verified 22 source/result module pairs with up to 2 variables. New end-to-end law transfers: **0**. No backend program was executed.

A fresh Codex 1 formation acquisition was run in two Python processes. Each generated 2072 plans; session B loaded 0 learned native constraints and consumed 0. Therefore cross-session constraint influence was **not demonstrated**: the replay yielded no authenticated UPat no-match constraints, and schema/constructor/callback failures were correctly excluded.

The prior 16 local exclusions were requalified as 12 operand relation refusals, two plan-field consumption defects and two schema rejections. None remains active. Existing law registry entries and historical industrial transfers are preserved.

Open work: native semantic contracts for mixed Bool/Int and ambiguous-width nodes; route-level behavioral equivalence; heterogeneous composition and Reverse for the new candidates; evidence-based relational constraint learning; binary lifting outside existing MLIR/LLVM/WASM profiles.
