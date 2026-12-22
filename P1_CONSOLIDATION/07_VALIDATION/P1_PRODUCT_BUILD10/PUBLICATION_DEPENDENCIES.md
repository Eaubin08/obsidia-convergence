# BUILD10 publication dependencies and replay limits

## Isolated publication base

The publication branch starts at native commit `064c3e87192b84cb9d7bea2770ac70c83f8f8882`. It excludes the concurrent AGY V6–V11 ancestry. The shared AGY worktree and its console files were not changed or staged.

## Packaged inputs

The branch contains the BUILD07–09 evidence files listed in `ARCHIVE_CONTENT_MANIFEST.json`, the BUILD10 source, tests, reports and the retained evidence archive. It also contains the non-console source records needed by BUILD10 and local native Python dependencies imported by the BUILD07–10 test set. Files already present at the native base with different contents were not overwritten.

The archive SHA-256 remains `e47a05d0c41802bbfcf3a395fc831a6f0a57484f8568182d8994d00e14c00e1a`.

## Dependencies deliberately left external

BUILD10's generator reads five static inputs under `assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/`: `CONSTITUTION_SOURCE_MANIFEST.json`, `CONSTITUTION_COVERAGE_MATRIX.json`, `CONSTITUTION_ARTICLE_NATIVE_MAPPING.json`, `LAWS_RULES_INVARIANTS_REGISTRY.json`, and `ARCHITECTURAL_JURISDICTION_MAP.json`. They are excluded because this publication must not include AGY console files. The BUILD10 source manifest records their original hashes. The generator and finalizer therefore cannot be replayed from this branch alone without those external inputs.

Several legacy native modules and three KX108 regression tests also differ between the shared campaign worktree and the isolated native base. They were not overwritten because their authorship and authority impact could not be separated safely from concurrent work. The original full replay remains available as `REPLAY_BUILD10.ps1`; use `REPLAY_NATIVE_BUILD10.ps1` to verify the published BUILD10 tests and retained archive without claiming a full regeneration.

## Isolated replay results

- BUILD10 tests: 15 passed.
- Combined historical regression attempt on the isolated base: 244 passed, 24 failed, 21 errors, 50 subtests passed. The failures/errors are retained as a version-skew and PRE-HOLD result, not converted to passes.
- No integration authority was granted; candidate patches remain unapplied.

## Adversarial scenarios not covered

- Forbidden resource enforcement has no direct BUILD10 replay test.
- Native replay/nonce control has no direct BUILD10 replay test.
