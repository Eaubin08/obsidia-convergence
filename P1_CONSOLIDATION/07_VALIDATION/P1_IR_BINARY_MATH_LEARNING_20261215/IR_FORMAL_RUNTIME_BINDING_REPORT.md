# Formal qualification and runtime binding boundary

Lean 4.36.0 strict compilation (`-DwarningAsError=true`) passes for `IR_REPRESENTATION_AND_COMPOSITION_V1.lean`. Its bounded unsigned bit-list theorem proves `valueOfBitsLE (bitsLE width value) = value` for natural values below `2^width`. The candidate descriptor roundtrip preserves scope/local identity, historical token, sort, epistemic phase, type key and source reference. Signature composition rejects a type seam mismatch; outer types are preserved on a compatible seam; loss labels compose associatively.

The axiom report is adjacent to the source. `candidate_term_roundtrip_complete` and function-composition associativity use no axioms; proposition/equality theorems use Lean's standard `propext`, and the bit arithmetic proof also reports `Quot.sound`. No `sorry` is used.

This formalizes a mathematical model, not the Python runtime or host ABI. Python connections are finite tests: exhaustive u8 bit/octets, boundary/vector signed i32, strict UTF-8, and selected graph/operator profiles. Runtime binding conformance is not formally proven. The historical `bounded_term_roundtrip` remains partial; the new complete descriptor theorem does not rewrite it or imply arbitrary runtime graph reconstruction.
