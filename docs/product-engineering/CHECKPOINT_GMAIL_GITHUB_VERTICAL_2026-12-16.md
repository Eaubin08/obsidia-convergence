# Vertical Gmail and GitHub connector checkpoint - 2026-12-16

## Worktree

- Repository worktree: `C:\Users\User\obsidia-p1-product-engineering`
- Branch: `p1-product-engineering`
- Base commit: `b1529ed85cf9d4516453b2f419d94f82622b6871`
- Product app: `assembly/g1_g2_runtime_v1/apps/p1_governance_console/frontend_product/`
- Local command: `powershell -ExecutionPolicy Bypass -File .\assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts\START_P1_PRODUCT.ps1`
- Default product route: `http://127.0.0.1:8413/product/`

## Gmail

The product app now has a progressive Gmail setup assistant and a provider-specific backend connector. It requests only `gmail.readonly`, uses OAuth authorization-code flow with PKCE S256, one-time state and `response_mode=form_post`, pins the callback to local loopback, exchanges codes with Google, verifies the mailbox through Gmail `users.getProfile`, encrypts the client secret and tokens with the existing Windows DPAPI vault, refreshes access tokens, revokes provider tokens and reads messages in bounded read-only mode. No account is marked connected until a real Gmail profile response is observed.

Google Cloud prerequisites are user-owned: enable Gmail API; configure Google Auth Platform consent/branding/audience; add the founder as a test user where applicable; create a Web Application OAuth client; place the exact callback shown by the app in its authorized redirect URIs; enter client ID and client secret in the assistant; then complete Google consent. Do not send OAuth secrets in chat. Google review requirements for restricted Gmail scopes may apply to broader publication.

State in this checkpoint: **built; local failure/security paths tested; externally blocked by missing user-owned Google OAuth credentials and consent; no account authenticated; no Gmail operation performed against a real mailbox.**

## GitHub

The app has a provider-specific GitHub connector using a user-created fine-grained personal access token. It verifies `GET /user`, lists authorized repositories through `GET /user/repos`, reads directory or UTF-8 file content through the Contents REST endpoint, supports paginated repositories, stores the token in the DPAPI vault, and can associate an actually observed repository with a project-scoped candidate relation. Removing the local token is clearly distinguished from revoking the token in GitHub settings. Project IDs are separated by Client and Founder environment; the API rejects cross-environment association.

For repository listing, GitHub requires Metadata read; file reads require Contents read. Select only repositories needed. No token was supplied, no GitHub account was authenticated and no real repository was read.

State: **connector built; unauthenticated refusal paths and configuration assistant tested; real provider path awaits the founder's limited token.**

## Validation performed

- Frontend typecheck and production build: PASS. Vite reports a 710 kB main JS chunk warning.
- Backend connector tests: Gmail/GitHub security and persistence checks PASS.
- Entire console backend suite: 109 passed.
- Playwright isolated browser task flow: 11 tasks, 0 failures. It used a local HTTP lab and a real stdio MCP laboratory and exercised organization editing, agent capability validation, workflow persistence, Founder campaign setup and manual return import.
- Gmail assistant browser check: PASS. Exact callback shown; no OAuth secret, connected account or Gmail capability present.
- GitHub setup assistant is captured without a token; no authenticated provider test was attempted.
- No client real effect was authorized or performed.

Evidence is in `docs/product-engineering/evidence/screenshots/gmail_vertical/`. The detailed matrix addendum is in `PRODUCT_CAPABILITY_MATRIX_2026-12-16.md`; security details are in `SECURITY_REPORT_2026-12-16.md`.

## Continuation

After the founder enters their Google OAuth client securely in the app and consents, verify the live callback, Gmail profile, refresh, list and revoke behavior in the user-owned account. After the founder supplies a fine-grained GitHub token in the app, verify account identification, repositories, read-only contents and project association. Continue the full product scope from the capability matrix; this checkpoint is not a product release or completion claim.

`KX108_ONLY=TRUE`; `FRONTEND_AUTHORITY=NONE`; `KX108_AUTHORITY=UNCHANGED`; `CONSTITUTION_MUTATION=FALSE`; `NO_CLIENT_REAL_EFFECT=TRUE`; `FREEZE=HOLD`; `RELEASE=HOLD`; `VOIE_B=HOLD`.
