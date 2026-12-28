# P1 constitutional convergence API for AGY

Version 1.0.0 adds a read-only linkage API; earlier BUILD07/08/09 identifiers remain unchanged.

`validate_evidence_index(entries)` checks shape, unique canonical IDs, status labels and non-empty source references. It does not interpret legal meaning.

`link_operation(operation, dispositions, product_capabilities)` accepts only explicitly declared canonical references and returns `CANDIDATE_LINKAGE_ONLY`, resolved/unresolved links, `constitutional_applicability=NOT_EVALUATED`, `authorizing=false`, and `execution_requested=false`. Missing evidence stays unresolved.

AGY must display native statuses and evidence provenance; it must not infer applicability, authority, ratification, legal validation, or execution permission. Operation decisions remain with the native governed path and KX108.

No console, GUI, backend, kernel or constitutional source changes are part of BUILD10. See `P1_AGY_INTEGRATION_EXAMPLES.json` and source schema `P1_CONSTITUTIONAL_EVIDENCE_LINKAGE_V1`.
