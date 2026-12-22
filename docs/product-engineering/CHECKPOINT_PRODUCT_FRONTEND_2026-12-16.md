# Product frontend reconstruction checkpoint — 2026-12-16

## Recovery

- Worktree: `C:\Users\User\obsidia-p1-product-engineering`
- Branch: `p1-product-engineering`
- Base/native checkpoint history is preserved; see `CHECKPOINT_2026-12-16.md` for BUILD08–11 provenance.
- New app: `assembly/g1_g2_runtime_v1/apps/p1_governance_console/frontend_product/` (React + TypeScript + Vite + React Flow). Legacy `frontend_v12/` remains intact and is not the new app's presentation architecture.
- Local launcher: from repo root `powershell -ExecutionPolicy Bypass -File .\assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts\START_P1_PRODUCT.ps1`; product URL `http://127.0.0.1:8413/product/`.
- Verified local runtime at checkpoint: `/api/health` returned KX108_ONLY, frontend NONE, authority unchanged and release HOLD; `/product/` returned HTTP 200.

## Construction

The new app contains Client and Founder environments; shared, scoped connections; real API/OpenAPI and MCP configuration journeys; local resource references; organization/collaborator editor; React Flow workflow editor; agent configuration and discovered-capability assignment; Founder project/campaign/handoff/import paths; BUILD and governance views. Backend additions provide operation/schema discovery, auth-header configuration, scoped local resources, agent validation, and MCP tool selection enforcement. The detailed truthful scope table is `PRODUCT_CAPABILITY_MATRIX_2026-12-16.md`.

## Validation evidence

- Frontend `npm run typecheck`: PASS.
- Frontend `npm run build`: PASS (bundle-size warning: main JS chunk 681.25 kB minified; consider splitting graph/editor routes).
- Backend `python -m pytest -q tests/test_p1_governance_console.py`: **100 passed**.
- Playwright task E2E against isolated app and local labs: **9 tasks passed, 0 failures**. It entered a synthetic secret, imported OpenAPI, made an actual HTTP lab call (200), negotiated stdio MCP and listed/called a read-only tool, created organization/collaborator, assigned a discovered API capability, denied a forged capability, saved a React Flow workflow, and completed a Founder project/campaign/manual handoff/return import.
- Restart/resume E2E: PASS across API/MCP connections, scoped resources, agent assignment, graph, organization mandate candidate, project/campaign and handoff return.
- Screenshots and machine-readable receipts: `evidence/screenshots/product-home.png`, `product-api-lab.png`, `product-mcp-lab.png`, `product-organization-lab.png`, `product-workflow-lab.png`, `product-founder-lab.png`, `product-restart-resume.png`, `product-e2e-results.json`, `product-e2e-resume-results.json`.
- Lab scripts are `tests/START_PRODUCT_LABS.ps1` and `tests/STOP_PRODUCT_LABS.ps1`. They verify the no-BOM config resolves to a dedicated database different from the default registry before startup. The generated lab DB and logs are ignored local artifacts.
- The general prior Playwright screenshots remain historical; the newer API/MCP screenshots provide direct lab evidence. `product-e2e-failure.png` and `product-resume-failure.png` are retained as failure evidence from an earlier test harness attempt and are not represented as a product PASS.

## Security and containment

See `SECURITY_REPORT_2026-12-16.md`. One earlier lab harness configuration containing a UTF-8 BOM fell back to the default local registry. It was detected; exact synthetic test records were removed, active organization restored to NOVA, and a byte-for-byte pre-cleanup DB backup retained with hash. Cleanup inventory is `evidence/test-fixture-cleanup.json`. The corrected harness validates path resolution before launching. No concurrent worktree or native engine was changed.

## Product limits and continuation

This checkpoint is not a complete P1 product or commercial delivery. Provider OAuth/account operations, remote/authenticated MCP variants, local executable invocation, full organization relations and governance, workflow conditions/output/dependency semantics and governed execution, complete Founder direction/reunification, BUILD08/09 end-user task journeys, task-context proof/mandate workflows, global search/history/undo/help, production security hardening, and full 92-page white-paper traceability remain unfinished or unqualified. No live external provider was authenticated. Tests use synthetic read-only labs. No client real effect was authorized or performed.

Resume on this branch, preserve the current files and evidence, continue the full capability matrix by end-user tasks, and run final global regressions after substantive implementation. Never merge to `main`; keep `FREEZE=HOLD`, `RELEASE=HOLD`, `VOIE_B=HOLD`.
