# Product composition checkpoint — 2026-12-16

## Recovery point

- Worktree: `C:\Users\User\obsidia-p1-product-engineering`
- Branch: `p1-product-engineering`
- Base product commit: `2be215f517a6bf356f495646e43397b30f4b5baf`
- Native BUILD11 merge retained: `667957f`
- Product frontend: `assembly/g1_g2_runtime_v1/apps/p1_governance_console/frontend_product/`
- Launcher: `powershell -ExecutionPolicy Bypass -File .\assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts\START_P1_PRODUCT.ps1`
- Product route and port: `/product/`, `http://127.0.0.1:8413/product/`

## Construction in this checkpoint

- Added a reusable relation panel to Organization and Workflow contexts. The backend builds and verifies snapshots with the existing Company Model C1 implementation. Only its supported relation vocabulary and endpoint kinds are offered. Relations are persisted as `DECLARED`/`CANDIDATE`, marked unverified, and cannot authorize decisions or actions. The Founder scope reports that this C1 Company Model is not available there.
- Relation endpoints resolve against the active Client organization and scoped, existing API/MCP/resource inventories. Forged IDs, incompatible endpoint kinds, cross-environment writes, duplicate links, and deletion of anything other than a candidate are rejected.
- Workflow responsibility selection now uses an existing collaborator reference. Collaborator service assignments are validated against services in the active organization.
- Founder campaigns can retain references to scoped resources and actual locally observed executor adapter IDs. Their assignment state remains `CANDIDATE_ONLY`; a manual handoff remains available and no external coding session is fabricated.
- API, MCP, and provider setup now use dedicated dialogs opened by visible actions, preserving the user's current context. Provider configuration records a candidate scope and does not claim an OAuth login or connected account.
- The laboratory harness allocates a unique database per run and records the database path used for backend restart verification.

## Validation

- `npm run build`: PASS (TypeScript and Vite). Vite reports a 690.32 kB main JavaScript chunk and a dependency directive warning; code splitting remains follow-up work.
- `python -m pytest -q tests/test_p1_governance_console.py`: **101 passed**.
- `npm run test:e2e`: PASS, 11 task assertions, 0 browser/server errors. Evidence covers a candidate GitHub scope, actual OpenAPI import and HTTP 200 lab exchange with a synthetic secret, actual stdio MCP negotiation/tool discovery/read-only invocation, organization and collaborator edits, discovered capability assignment to an agent, rejection of a forged capability, a Company Model relation from collaborator to workflow, saved workflow, Founder resource/executor candidate assignment, and handoff return import.
- `npm run test:resume`: PASS after stopping and restarting the backend against the same isolated database. The test reopens the relation and checks the campaign resource/executor candidate IDs.
- Screenshots and machine-readable receipts are in `evidence/screenshots/`; `CHECKPOINT_MANIFEST_V16.json` records hashes for the key receipts and screenshots.

## Truthful scope and remaining work

This checkpoint is an implementation milestone, not product completion, usability approval, or commercial delivery. The relation panel composes a bounded subset of Client objects through Company Model C1; it does not yet compose every actor, mandate, agent, project, campaign, proof, and capability type across both environments. Candidate relations do not mean validated or active relationships. Founder campaign resource/executor links are candidates. Provider setup is not OAuth and no provider account operation was qualified. MCP evidence is limited to the local stdio laboratory; API evidence is limited to the authorized local HTTP/OpenAPI laboratory. No client real effect was authorized or performed.

Still incomplete or externally blocked: broader organizational responsibilities/delegations and resource relations; relation actions from every entity detail; workflow condition/data mapping/output/dependency editing and native operation preparation; full BUILD08 analysis and BUILD09/Obsidure construction/repair user journeys; complete Founder goals, machines, missions, checkpoints, reunification and qualification; provider OAuth and vendor-specific operations; remote/authenticated MCP; contextual mandate/proof requests; search, global history/undo/help; and full traceability to the 92-page white paper. Maintain the full capability matrix and do not infer completion from the tests above.

## Invariants

`KX108_ONLY=TRUE`; `KX108_AUTHORITY=UNCHANGED`; `FRONTEND_AUTHORITY=NONE`; `SIGMA_AUTHORITY=CONSULTATIVE_ONLY`; `CONSTITUTION_MUTATION=FALSE`; `NO_CLIENT_REAL_EFFECT=TRUE`; `FREEZE=HOLD`; `RELEASE=HOLD`; `VOIE_B=HOLD`.

Resume on this branch from this checkpoint. Preserve native engines, prior evidence, concurrent worktrees, and the legacy AGY frontend. Do not merge to `main`.
