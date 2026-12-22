# Lean model and runtime binding

Lean 4.36.0 compiled `IR_STRUCTURAL_LAWS_BOUNDED_20261216.lean` with `-DwarningAsError=true`. The captured `#print axioms` output contains no `sorryAx`; some list/proposition lemmas depend on `propext`.

The model proves bounded recursive tuple formation, paired tuple reordering, a two-position permutation inverse, homogeneous array formation, rejection of a heterogeneous scalar array, and residual/reverse composition equations. These are proofs about the Lean model. They do not prove that the Python validator, GLib or Gio implementation conforms to the model. Runtime behavior is independently exercised in the WSL JUnit and native campaign reports.

The residual restore lemma is a small list equation, not a proof of residual minimality. No canonical alphabet change or semantic equivalence claim follows.

Supplemental bounded proof `LEAN_COMBINATORIAL_FORMATION_OBLIGATIONS_20261216.lean` compiles with Lean 4.36.0 and `-DwarningAsError=true`. Its five `#print axioms` results report no axioms. It proves the enumerated 2×2 mixed-radix batch covers four candidates while the same-offset diagonal covers two, plus bounded signature-homogeneity and residual-order statements. These are model properties; Python, GLib, Gio and Tinygrad conformance is established only by the separately reported executions, not by Lean.


## Addendum ? 16 December 2026, bounded shared UPat execution

The read-only Codex2 archive `P1_TRANSLATOR_CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip` was verified at its communicated SHA256. Its archived Tinygrad 0.14 wheel and formation adapter were extracted only into a temporary directory. The adapter executed the current Codex1 schema formation source, and the archived UPat/PatternMatcher acquisition ran against 189 catalogued patterns: 189 generated witnesses directly matched; 949 schema witness plans were generated and validated; 163 complete matcher witnesses were accepted; 146 graph rewrites were applied; instrumentation disagreements were zero. There were 26 matcher refusals/callback failures after direct UPat matching and no witness failures within the budget. This is bounded native execution, not a proof of universal rewrite semantics or exhaustive domain combinations. Codex2 ZIP/worktree remained unchanged. Evidence: `IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json`.

The current Windows targeted suite passed 45/45, and the seven historical selectors passed 7/7 in a separate replay. `CONSOLIDATED_CAMPAIGN_JUNIT.xml` contains these 52 selected cases from the current replays. The historical full Windows baseline remains 201 PASS, 1 FAIL, 6 SKIP.


## 2026-12-16 continuation evidence boundary

No new Lean compilation was completed in this continuation. The existing bounded Lean 4.36 source, compile transcript and #print axioms results remain archived. They establish the stated model properties only; they do not prove Python, GLib or Gio implementation conformance. Generic constraint induction, SQLite persistence, source metadata normalization and runtime composition remain implementation evidence with independent artifact/test provenance. The attempted Windows elan resolution targeted 4.37, did not complete and was stopped; it is not counted as a proof run.
