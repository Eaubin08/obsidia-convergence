# Formal/runtime binding report

Lean 4.36.0 compiled the three new candidate-model theorems with warnings treated as errors. `#print axioms` reports no axioms for all three theorems. The two ordered-signature roundtrip theorems report no axioms. The model captures a recursive type-tree constructor and an ordered parameter list with an arity invariant. No executable refinement proof binds those Lean definitions to Python, PyGObject, GLib, JSON Schema, or the Codex 2 runtime. That obligation remains OPEN.
