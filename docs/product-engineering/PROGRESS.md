# Product engineering progress - 2026-12-16

This addendum updates the initial audit. The initial matrix records the state before implementation; this file records verified follow-up construction.

## Built in the isolated worktree

- Organization states are stored per ID in the existing SQLite registry, with an active-organization pointer. NOVA Commerce remains marked as synthetic demo data.
- The CLIENT organization screen now has create-empty and select-organization controls. A new organization starts with empty collaborators, agents, apps, workflows and services.
- Added candidate collaborator creation, responsibility and mandate edits, organization activity edits, service additions and business-rule additions. These are candidate records, not activated constitutional authority.
- Updates survive a new FastAPI app instance opened against the same SQLite database. `test_95_v16_organization_candidates_persist_and_isolate_from_nova` checks restart persistence and that NOVA remains separate.
- Added a reusable workflow graph editor module with candidate steps, explicit connections, discovered MCP/API capability selection, agent/person assignment, conditions, inputs and outputs. A workflow can be created from the CLIENT screen; graph references are checked against the active organization and discovered CLIENT capabilities before persistence. `test_96` checks structure validation and restart recovery.
- Added a confirmation-gated V15 vault migration command. It encrypts mapped legacy secrets in place without printing values, and refuses the migration without changing the source vault when a secret cannot be bound to a saved service. `test_97` checks successful encryption and fail-safe behavior. No V15 vault file was present in this isolated worktree, so no user credential file was touched.
- API/MCP connection hardening and provider-readiness reporting are described in `RAPPORT_SECURITE.md`.
- The same Connections center is available in CLIENT and FOUNDER; API and MCP records plus provider candidate settings are keyed by environment. Test 90 negotiates real MCP lab servers in both environments and confirms cross-environment invocation is denied. Tests 91 and 92 verify HTTP and provider configuration isolation.
- Sanitized, real protocol exchange results are retained in `evidence/mcp_stdio_lab_exchange.json` and `evidence/http_openapi_lab_exchange.json`.

## Native convergence recovery

- The dedicated native worktrees are intact and clean: BUILD10 is `f224592318bac54189c94895921a966f07b45749`; BUILD11 is `36cec33995d93a4dd7a7fa2553ee37f003e667be`, based on BUILD10. Codex 3's separate worktree contains dirty WIP and was not touched.
- Native BUILD08, BUILD09 and BUILD10 engines, contracts, historical proofs, and BUILD11 replay/dependency closure exist on `p1-native-build11`. These sources are being integrated by Git ancestry into this product branch, not recreated. Their historical results are not frontend validation.
- BUILD11's published receipt reports clean replay: BUILD10 generator PASS, BUILD10 native 15 PASS, BUILD10+11 native 25 PASS; the historical broader regression remains 263 PASS, 5 FAIL, 21 ERROR, 50 subtests PASS. The branch explicitly retains HOLD and no authority grant.

## Verification

- Targeted tests: 5 passed (`test_90`, `test_91`, `test_92`, `test_94`, `test_95`). This includes real loopback HTTP calls and real MCP stdio negotiation/invocation in the lab tests.
- Latest targeted verification of graph, migration, organization and connection cases: 7 passed (`test_90`, `test_91`, `test_92`, `test_94`, `test_95`, `test_96`, `test_97`). The full suite result below predates the workflow graph and migration additions and must be rerun before a final delivery claim.
- Full historical suite after the graph editor and migration were added: 75 passed, 22 failed in 29.89 s. The same 22 environment/dependency failures remain as in the initial run: translator L2, BUILD07-10, constitutional source files and worktree counters are not available in this checkout. See `AUDIT_ET_RECUPERATION.md` for named tests and consequences.
- `node --check frontend_v12/app.js` passed. The local server restarted successfully; `/v12` returned HTTP 200 and `/api/health` returned KX108_ONLY, FRONTEND_AUTHORITY=NONE and RELEASE=HOLD.

## Not yet verified

- Chrome UI click-through and real screenshots remain unavailable. The extension is visible in the app inventory, but Computer Use still reports that Chrome access was not approved.
- The frontend changes have syntax and API coverage, but have not received visual or ergonomic founder review.
- Workflow graph editor now supports candidate add/remove/connect, input/output, conditions and agent assignment with persistence, but does not execute business effects and cannot bypass native governance.
- The full client and founder journeys from the mandate remain under construction. No release, freeze, sovereign decision or client real effect is claimed.
