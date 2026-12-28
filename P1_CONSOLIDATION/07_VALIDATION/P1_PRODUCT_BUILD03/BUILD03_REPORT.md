# P1 Product BUILD03 ? Structure, lifecycle and impact analysis

## Result

BUILD03 adds an additive, read-only organization structure and lifecycle projection over the existing Company Model C1 snapshot and BUILD02 actor/assignment extension. The profile composes BUILD01 completeness, BUILD02 declarations, typed structure relations, explicit-time transition candidates, before/after comparison, impact paths, deterministic queries and local documentary replay.

C1, BUILD01 and BUILD02 remain unchanged. Unit structures may be hierarchical, functional, matrixed or temporary. Only the explicitly parent-semantic `UNIT_PARENT_OF_UNIT` relation is cycle-checked. Start bounds are inclusive and end bounds are exclusive. Candidate transitions bind to exact C1 and BUILD02 hashes; stale bases hold. A projection remains `PROJECTED_STATE`, never `AUTHORIZED_STATE`.

Assignments, responsibilities, resources and mandate references remain declarations. A replacement gets a distinct target assignment and cannot inherit permissions, mandates, delegations or approval powers. Mandate references intersected by a change are flagged for separate native review; BUILD03 does not call C655 writers, C675 anchoring or C875 resolution.

## Native contracts examined and reused

- `periphery/company_model_v0.py`: `verify_company_model_snapshot_v0` validates the existing C1 structure and hash.
- `periphery/company_model_compat_v0.py`: existing `canonical_hash` supplies deterministic unkeyed hashes.
- BUILD01 `build_organization_completeness_profile` is composed through BUILD02.
- BUILD02 `build_organization_actor_assignment_profile` supplies actor, assignment, unit, resource and temporal diagnostic context. Its existing temporal-status primitive is reused for projected assignment boundaries.
- Administration intake, constitutional jurisdiction, S11-S13, S22, C655/C675/C875, admin CLI, structural router and replay references were inspected. Native C655 mandate lifecycle events append to a separate lab/registry event chain and require approval/signature context; they are not organization transitions. No mandate lifecycle event, registry write, anchor, signature, PRE/POST execution or router/translator call occurred in BUILD03.
- Native consumers and reference hashes are enumerated in `BUILD03_SOURCE_MANIFEST.json`; dependency source files are referenced rather than copied into the archive.

## Demonstration

`BUILD03_EXAMPLES_INPUT.json` and `BUILD03_EXAMPLES_OUTPUT.json` contain twelve synthetic scenarios A-L. The set covers an initial multi-service organization with human actors, an external provider, software agents and a technical resource; departure, replacement, transfer and closure; matrix relations; permission injection; interorganization confusion; historical/future queries; repeated replay; stale snapshot rejection; and unknown responsibility coverage.

Scenarios G, H and K are refused by the projection. All examples use invented identifiers and evidence references. They include no real actor or personal data.

## Qualification

- BUILD03: 37 passed, 0 failed.
- BUILD01 regression: 20 passed, 0 failed.
- BUILD02 regression: 28 passed, 0 failed.
- Historical isolated suites: admin intake 6, structural router 13, S22 5; 24 passed total, 0 failed.
- Campaign total: 109 passed, 0 failed. S11-S13 were not replayed; the prior stop-line identifies synthetic signatures and C655 lab-store lifecycle behavior. No historical test was edited.
- Shared dependency fingerprints matched before and after qualification. BUILD02 archive hash matched its supplied baseline. The current translator fingerprint differs from the one recorded in BUILD02, but remained identical before and after this BUILD03 qualification; BUILD03 did not modify it.

## Boundaries

All outputs are declarations, diagnostics or detached projections. A local hash chain proves only local byte consistency, not source authenticity, external trust or anti-rollback. No legal fault, economic impact, responsibility validity, mandate revocation, identity authentication, permission or execution is inferred. See `BUILD03_LIMITATIONS.md` for contract and replay boundaries.

## Next

BUILD04 should connect mission and bounded-delegation references to existing native lifecycle consumers, add a read-only administrative product view, and provide context-bound responsibility/permission/mandate review preparation without adding a permission engine or duplicating registries. See `BUILD03_NEXT_BUILD.md`.
