# Binary representation and mathematical transformation learning

## Construction and qualification

The campaign preserves the historical twelve-token IR. The candidate grammar now forms all 12 tokens and rejects mismatched native scalar/type pairs, decimal NaN/invalid lexical values, native-tree path/member mismatch, operator arity mismatch, unqualified arithmetic types and unsupported string arithmetic. ADD/SUB semantic formation is deliberately qualified only for the arbitrary-precision `integer` profile: bounded integer overflow and IEEE operator semantics remain unqualified.

The binary codec exposes low-to-high bits and octet packing. The finite u8 profile was exhaustively compared for all 256 values with Python little-endian bytes. A bounded Lean theorem establishes the corresponding list-of-bits natural-number roundtrip. This is not a proof of Python implementation conformance or of general ABIs. Signed i32 uses the named width/signedness/byte-order profile and boundary vectors. Strict UTF-8 preserves accepted text without Unicode normalization. IEEE binary32 demonstrates and records rounding for a finite sample.

The transformation law registry checks exact representation seams, preserves downstream preconditions as seam obligations, intersects declared invariants, carries evidence references and propagates losses. The partial relation algebra derives only explicitly listed candidate relations; it does not infer a cause from temporal order. Its outputs remain candidates rather than observed or canonical edges.

The bounded learning demonstration records native standard-library contract origins, exercises multiple examples and counterexamples, and reuses two encoder/decoder compositions. This is auditable contract extraction and profile testing, not autonomous rule discovery.

## Model comparison

Model A was executed for equal JSON payloads with distinct source references; it preserves data structure but does not establish two external entity identities. Model B was executed for scoped entities, ADD/SUB distinction and typed term formation. Model C's proposed extra token names still have no complete semantics or validator; it is therefore marked unimplemented and not scored as a failed or superior model. The same conceptual probe list is recorded, with limits for APIs that cannot exercise a case.

## Corpus and formal limits

Prior reports list 137,804 raw descriptors and 10,745 grouped forms. This pass did not reprocess those descriptors; they remain an industrial corpus index, not newly qualified capabilities. No raw COM, WinRT, ETW or D-Bus wire layout was qualified here. The prior D-Bus introspection reconstruction/Gio acceptance remains a structural result, not a raw binary or service behavior proof.

The new Lean file compiles under Lean 4.36.0 with warnings as errors. It proves the finite descriptor roundtrip including sort, bounded unsigned bit-list roundtrip, signature seam rejection and loss-label composition associativity. It does not prove Python adapter conformance, universal sufficiency, minimality, or runtime behavior. Previous eight application theorems and Codex2's ADD/SUB theorem were not rebuilt or modified.

AT-SPI bindings are installed, but this pass has no qualified controlled GTK application. The Codex2 archive was hash-verified and read-only; no Codex2 worktree or source was modified. KX108 mother, authority rails and holds remain untouched.
