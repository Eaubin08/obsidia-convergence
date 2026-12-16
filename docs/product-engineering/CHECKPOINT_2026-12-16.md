# P1 Product Engineering checkpoint — 2026-12-16

## State and recovery

- Isolated worktree: `C:\Users\User\obsidia-p1-product-engineering`
- Dedicated branch: `p1-product-engineering`
- Branch base: `origin/p1-governance-console-v1` at `d9fa012`
- Native BUILD11 merge: `667957f`; BUILD11 source branch `p1-native-build11`, published source commit `46db8ea` (source receipt records push verification).
- BUILD10 source branch: `p1-native-build10`, commit `f224592318bac54189c94895921a966f07b45749`.
- Original Codex 3 native worktrees were inspected read-only and left untouched. BUILD11 includes BUILD10 ancestry. No motor was rebuilt.
- Do not merge this branch to `main`. Product branch remains `KX108_ONLY`; `FREEZE=HOLD`, `RELEASE=HOLD`, `VOIE_B=HOLD`.

## Recovered native constructions

BUILD08, BUILD09, BUILD10 and BUILD11 sources, reports, manifests and validation archives are present under `P1_CONSOLIDATION/07_VALIDATION/`. The BUILD11 adapter verifies its published manifest by hashing each listed file. Qualification and Founder views now read native receipts, expose the BUILD11 receipt, and keep the recorded historical failures visible. `P1_PRODUCT_BUILD11/TEST_REPORT.json` records its broader BUILD07–09 regression as 263 PASS, 5 FAIL, 21 ERROR, 0 SKIP and 50 passed subtests. This is a reported native result, not a clean green suite.

## Product changes in this checkpoint

- Founder workspace now separates read-only native build receipts from user-created campaigns and shows an explicit `EXTERNAL_STATE_NOT_OBSERVED` status for PC2.
- Founder can create projects and campaigns through persisted API routes, view the saved records, prepare a manual candidate instruction, and import a return while preserving the original campaign/project and retaining the raw report as a declaration.
- Added tests for project/campaign persistence across registry restart and campaign context preservation during report import.
- Replaced the 13 priority provider monograms with local Simple Icons marks (CC0); attribution is in `frontend_v12/logos/ATTRIBUTION.md`.
- Added a read-only BUILD11 manifest and receipt endpoint: `GET /api/v11/build11/status`.

## Verification performed

- Product regression suite: **95 passed, 5 failed**. The five existing failures concern missing IR L2 runtime linkage (tests 04, 13, 16), a hard-coded expectation of 9 dirty files when this isolated worktree reports 0 (test 24), and a historical resource count expectation of at least 7 when the live adapter reports 6 (test 30). None is represented as passing.
- Focused product tests, including the new persistence and import cases: **10 passed**.
- Native BUILD10/11 focused tests: **12 passed**. An earlier combined native replay of the BUILD10 and BUILD11 targeted checks recorded **25 passed**.
- Playwright Chromium headless, local application on `127.0.0.1:8412`: Client organization/process navigation, Client and Founder connection pages, 12/12 visible provider logos loaded, Founder project and campaign creation, instruction preparation, return import, persistence and page-error check. **No page errors.**
- Browser checks used the installed local Playwright cache and did not invoke CUA. No live MCP laboratory handshake or external provider authentication was performed in this checkpoint.
- `node --check frontend_v12/app.js`, Python `py_compile` on modified adapters/API, and `git diff --check` passed.

Temporary browser-test projects/campaigns were removed from the local product registry after capture. The screenshots retain the interaction evidence and show the synthetic validation data used for the run.

## Evidence

- [Client organization](evidence/screenshots/client-organization-2026-12-16.png)
- [Client processes](evidence/screenshots/client-processes-2026-12-16.png)
- [Client connections](evidence/screenshots/client-connections-2026-12-16.png)
- [Founder connections](evidence/screenshots/founder-connections-2026-12-16.png)
- [Founder projects, campaigns, handoff and imported return](evidence/screenshots/founder-campaigns-2026-12-16.png)
- [Product home](evidence/screenshots/product-home-2026-12-16.png)

## Launch and manual resumption

From PowerShell:

```powershell
Set-Location C:\Users\User\obsidia-p1-product-engineering\assembly\g1_g2_runtime_v1\apps\p1_governance_console
.\scripts\START_P1_CONSOLE.ps1 -BindHost 127.0.0.1 -Port 8412 -PythonExe python
Start-Process http://127.0.0.1:8412/v12
```

The script reports the health endpoint and authority/release state. Open **Fondateur → Campagnes & Reprises** to create a project, create a candidate campaign, resume it, prepare a manual instruction, and import a return. Open **Client → Mon Organisation**, **Mes Opérations & Processus**, or **Mes Ressources & Outils** for the captured Client paths. A headless Chromium validation can be repeated with local Playwright; browser interaction through CUA is not required.

## Next work

Continue the full product build on this branch: complete Client organization editing and workflow operations, real MCP laboratory negotiation and API/OpenAPI diagnostics, connector configuration flows, governance proof requests in task context, and Founder checkpoints/resume. Do not claim external connections or effects until exercised against the real service and native gate. Keep the existing authority boundaries and HOLD states.
