# Application model convergence contract — candidate, 2026-12-15

Shared source-to-IR handoff: `application_model_to_operational_ir(model, source_ref=...)` in `obsidia_application_model_discovery_v1.py`.

The contract consumed by its verifier is `contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json`. It explicitly binds to the historical alphabet source SHA256 `5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded`; it does not claim to be canonical historical graph syntax.

Each node carries a historical token, deterministic node id, source reference, native payload, epistemic status and source-family node kind. Relations reference extant node ids and state `causality=NOT_ASSERTED`. The complete source model is retained alongside the candidate projection; native type identifiers, signatures, parameters, annotations and fields are not discarded by the handoff.

The consumer must distinguish metadata declaration, action availability, local observation, invocation and authorization. Projection hashes check internal integrity only. The verifier rejects authority-field changes even if the caller recomputes the projection hash. CALL and WRITE records are descriptions unless a separate controlled-lab observation carries an observed status.

Codex 2 can consume this contract by passing a typed source model through the shared projection and preserving source schema and provenance. This pass did not read or modify the Codex 2 worktree and did not add Kernel Language mappings.

## Codex 1 / Codex 2 independent corpus boundary

This pack records only Codex 1 application-model evidence and the finite-corpus IR research. Codex 2's worktree was not read or modified. A later comparison is pending and must retain independent provenance; no Codex 2 conclusion is assumed here.
