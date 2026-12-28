# BUILD03 limitations

- Company Model C1 remains the sole native company model. BUILD03 adds declared units and relations linked to exact C1 and BUILD02 hashes; it does not reconstruct or extend the historical C1 schema.
- Unit nature, ownership, hierarchy, supervision, coordination and collaboration remain declarations. The reference and evidence fields are not authenticated.
- Only `UNIT_PARENT_OF_UNIT` has a cycle prohibition. Matrix, reciprocal collaboration, functional reporting and coordination are represented as typed relations and are not forced into one tree.
- Missing relationship time bounds are retained as temporally `UNKNOWN`; explicit start is inclusive and explicit end exclusive. No system clock is read.
- Assignment lifecycle transitions are documentary candidates. Suspension, resumption, ending, archive, mutation, replacement, unit closure and transfer do not mutate a source snapshot or native store.
- Target assignments have their own references and declared fields. Permission, mandate, delegation, approval and execution properties are rejected or prohibited from inheritance. Existing mandate references are review signals only.
- Cross-organization assignments are refused by this projection. An interorganization relation with declared provenance/evidence refs remains `EXTERNAL_PROOF_REQUIRED`; those references are not proof.
- Impact analysis only identifies direct record changes, explicit relation paths, potential review items and unknowns. It does not estimate economics, criticality, fault, legal responsibility or automatic revocation. A single observed dependency is not a defect without an explicit continuity/coverage rule.
- Local documentary replay recomputes the same deterministic projection and checks an unkeyed hash chain. It does not establish external authenticity, trusted time, anti-rollback, registry continuity or authorized state.
- C655 mandate registration/lifecycle, C675 anchoring, C875 resolution, native signatures, PRE/POST and client execution are outside BUILD03. Native authority lifecycle remains distinct from declared organizational lifecycle.
- Historical anomalies are preserved: local C1 differs from historical C1 reference; the historical XML differs; historical C0/C2 artifacts were unavailable in prior qualified work; S11-S13 were not replayed.
- The current translator SHA-256 differs from the hash recorded in the BUILD02 evidence. BUILD03 observed and preserved its current fingerprint; the change is not attributed to this pass.
