# Gmail configuration repair checkpoint - 2026-12-16

## Base and publication

- Worktree: `C:\Users\User\obsidia-p1-product-engineering`
- Branch: `p1-product-engineering`
- Starting commit: `e4806b5302ff311c6d29998fe3b8a3fef7755b7f`
- Product URL tested: `http://127.0.0.1:8413/product/`
- Scope: Gmail setup save/import/restart, dynamic connector readiness, GitHub setup status, Ollama read-only local probe.

## Finding and correction

The form holds edits in browser state until the user presses **Enregistrer la configuration sécurisée**. A GET status remains unconfigured before that explicit POST. In the live port 8413 browser reproduction, pressing the save action sent `environment`, `client_id`, and `client_secret`; the backend returned HTTP 200 with `configured=true`, `client_secret_configured=true`, and `connected=false`. Thus no DPAPI or POST failure reproduced in the current process; the earlier blank status is consistent with the save action not being submitted, though the founder's earlier browser session was not available to reconstruct.

The assistant now imports a bounded Google OAuth JSON Web client file locally, fills the two fields without uploading the file, returns readable validation/storage errors, updates its saved state immediately, and shows the Google consent continuation button after success. The catalog reads current Gmail/GitHub state and performs a real Ollama read-only `/api/tags` probe. GitHub no longer inherits a generic HTTP readiness label. The Ollama configuration panel exposes the probe even when readiness is dynamically computed.

## Validation evidence

- Browser submitted a synthetic OAuth client manually in CLIENT and a second synthetic OAuth Web JSON file in FOUNDER. Both POSTs returned HTTP 200; no provider authorization was started.
- Restarted the actual 8413 server. Both environment records were restored; the UI showed the saved client ID and Continue action while the secret remained absent from frontend responses. DPAPI decrypted each secret in the restarted backend and neither plaintext value appeared in the vault file.
- Synthetic test records were deleted after verification. Current Client and Founder Gmail status is unconfigured and disconnected.
- Browser exercised the GitHub setup assistant; status remained `TOKEN_CONFIGURATION_REQUIRED`, with no token or remote request.
- Browser exercised Ollama's visible probe. The local HTTP `/api/tags` exchange succeeded and returned 3 observed models; no inference was run.
- Console backend suite: 111 passed. TypeScript check and Vite production build passed. Build still reports a large main chunk warning.

Sanitized results and screenshots: `docs/product-engineering/evidence/screenshots/gmail_vertical/`.

## Remaining external checks

- Gmail OAuth against a real Google account remains unperformed until the founder configures an owned OAuth Web client, registers the displayed callback, and gives consent.
- GitHub authentication and repository access remain unperformed until the founder supplies their limited token through the app.
- This checkpoint does not complete the P1 product scope. Continue from `PRODUCT_CAPABILITY_MATRIX_2026-12-16.md`.

`KX108_ONLY=TRUE`; `FRONTEND_AUTHORITY=NONE`; `KX108_AUTHORITY=UNCHANGED`; `CONSTITUTION_MUTATION=FALSE`; `NO_CLIENT_REAL_EFFECT=TRUE`; `FREEZE=HOLD`; `RELEASE=HOLD`; `VOIE_B=HOLD`.
