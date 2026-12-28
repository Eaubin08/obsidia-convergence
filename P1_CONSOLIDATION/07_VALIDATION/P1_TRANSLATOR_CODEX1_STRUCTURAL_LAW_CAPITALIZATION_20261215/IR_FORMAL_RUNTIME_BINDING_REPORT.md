# Formal/runtime binding report

Lean 4.36.0 compiled `IR_STRUCTURAL_EDIT_RESIDUAL_LAWS_V1.lean` with warnings treated as errors. The model covers list insertion/removal, cardinality-checked residual reconstruction, and the empty-tuple boundary. `#print axioms` output is preserved in `LEAN_STRUCTURAL_EDIT_AXIOMS.log`; reported proofs depend on `propext`. Runtime conformance to Python/Gio remains OPEN.

The Python implementation is exercised separately by the targeted JUnit suite. This separation does not establish a formal refinement proof between the runtime and Lean model.
