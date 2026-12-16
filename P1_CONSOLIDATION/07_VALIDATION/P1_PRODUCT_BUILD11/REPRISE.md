# Reprise BUILD11

Worktree: `C:\Users\User\obsidia-p1-native-build11`; branch `p1-native-build11`; base BUILD10 commit `f224592318bac54189c94895921a966f07b45749`.

Run `P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD11\REPLAY_BUILD11.ps1` from PowerShell. It verifies pinned source inputs, builds BUILD10 artifacts in an isolated `git archive` extraction, runs BUILD10 native checks, BUILD11 adversarial and snapshot tests, then the targeted BUILD07–09 regression. Historical expected holds remain nonzero and are reported, not reclassified. External runtime/tool versions and Python environment are stated in the replay report.

Current targeted result after dependencies: 263 PASS, 5 FAIL, 21 errors, 50 subtests PASS. The remaining four Sigma failures, one PRE HOLD mismatch, and 21 POST setup errors are preserved. C132 independent measures, authenticated EAH and binding remain absent; no positive PRE/POST/Binder path was invoked.
