# Product frontend security report — 2026-12-16

## Verified controls

- The new frontend has no sovereign authority; backend health reports `KX108_ONLY`, `frontend_authority=NONE`, `kx108_authority_unchanged=true`, and `release=HOLD`.
- API secrets are entered through a password control and retained by a vault reference. The lab test receipt explicitly confirms the secret was not included.
- API calls in the browser journey were sent only to the loopback HTTP laboratory and produced an actual response. The lab's read-only endpoint requires its synthetic API key.
- Agent capability assignment is checked against capabilities discovered by the backend; a forged MCP capability received HTTP 422 `AGENT_TOOL_MUST_BE_A_DISCOVERED_CLIENT_CAPABILITY`.
- MCP stdio tools were negotiated and invoked against a synthetic read-only lab. The MCP tool-selection backend rejects calls to tools not selected for that connection.
- Client and Founder resource/connection scope is separated in the registry and checked after restart.
- Company Model candidate links are created through native C1 constructors and snapshot verification. Backend endpoints resolve both objects in the active Client organization, enforce the native relation-kind/type subset, reject duplicates and cross-environment writes, and allow deletion only for scoped candidate links. Native Company Model claims remain `UNVERIFIED_ORGANIZATIONAL_CLAIM`, `allowed_to_act=false`, and do not authorize actions.
- Founder campaign resource IDs must resolve to existing FOUNDER-scoped resources; executor IDs must resolve to currently observed adapters. The backend labels saved assignments `CANDIDATE_ONLY` and records observed adapter state without claiming execution or connection to an external session.
- Collaborator service assignments and workflow human-responsible references are checked against the active organization before persistence.
- Test data was created in a verified separate SQLite database after confirming config resolution. The earlier BOM-related run had touched the default local registry; exact test-created entries were removed, NOVA restored, and the pre-cleanup registry was preserved at `assembly/g1_g2_runtime_v1/apps/p1_governance_console/data/p1_console_registry_pre_e2e_cleanup.sqlite` (SHA-256 `252b7fae14550c624b0ae13e8b151c2c93d5f8db854fb4b5b3cc01b4fb034b90`). Cleanup inventory: [test-fixture-cleanup.json](evidence/test-fixture-cleanup.json).

## Remaining review items

- This is not a penetration test or full review of every native connector, protocol transport, OAuth path, or OpenAPI-described destination.
- Confirm the vault's production-grade encryption, OS/user access controls, rotation, backup, and binding of each secret to a specific approved destination before broader deployment.
- Review SSRF controls, redirect handling, DNS rebinding/private-network policy, STDIO executable/argument allowlists, imported MCP config validation, request-size/time limits, and logging redaction for every adapter.
- Review authentication and authorization between the two environments and the backend, including multi-user deployment. Local registry scoping alone is not identity security.
- Do not enable client real effects. No frontend or connector decision authorizes an operation; native KX108 remains authoritative and release remains HOLD.


## Provider connector addendum - 2026-12-16

### Gmail

- OAuth configuration and token values use the existing Windows DPAPI vault, with binding values derived from environment and provider client ID. The JSON vault contains ciphertext, not the client secret, access token or refresh token; targeted Windows tests checked that the supplied synthetic secret was absent from the vault file and response.
- The callback is restricted to local loopback, accepts only form-urlencoded POST, checks a short-lived one-time state and Google issuer, compares the stored redirect URI, and consumes state before code exchange. PKCE S256 is used. The authorization code is kept out of the callback URL by Google `form_post` mode.
- Only `gmail.readonly` is requested. Capabilities are withheld until the actual Gmail profile endpoint returns the same mailbox after code exchange. Mail list and metadata reads are bounded. A token refresh failure that is `invalid_grant` moves the record to reauthorization-required; revoked local credentials are removed only after Google revocation succeeds or reports an already-invalid token.
- Production OAuth approval, restricted-scope verification/security assessment where applicable, external account consent, and long-duration refresh-token behavior were not tested. No external OAuth response or mailbox was simulated.

### GitHub

- Requests use a fixed `https://api.github.com` base, fixed HTTPS endpoints, no redirects and a bounded timeout. Tokens are sent only as bearer authentication and stored with DPAPI binding to the fixed provider destination and environment. The API never returns the token.
- The UI requests only a user-created fine-grained token. Repository listing requires Metadata read; file reads require Contents read. Read endpoints only are implemented. The API labels connection established only after authenticated user and repository responses from GitHub.
- Removing a token from the local vault is not represented as GitHub revocation. The user is directed to revoke it in GitHub settings.
- No actual GitHub token was entered; provider authentication, real repository exposure, organization approval and remote file reads remain unverified.

### Environment and authority

- Client candidate project IDs and Founder project IDs are resolved in separate storage paths before a repository relation can be recorded. Cross-environment project references are rejected.
- Provider capability IDs enter agent/workflow validation only after a provider connection status is backed by an observed account identity. This is connection/discovery, not KX108 permission or business authorization.
- `KX108_ONLY`, frontend authority `NONE`, `NO_CLIENT_REAL_EFFECT`, and release/freeze `HOLD` remain unchanged.

## Gmail configuration save and import repair - 2026-12-16

- The save route now returns stable, sanitized error reasons for DPAPI failure, legacy vault format, filesystem write failure, and registry persistence failure. The browser maps these reasons to French remediation text; native exception text and secret contents are not returned.
- OAuth JSON import parses only a bounded Google `web` client file in the browser, fills the form, and never uploads or persists the source file. The secret remains in a password input until explicit save, then is cleared from React state.
- On the observed port 8413 instance, form submission succeeded in both scopes with synthetic data. Only explicit submission writes state; input alone is not a backend operation. A real server restart preserved both records and DPAPI decrypted each synthetic secret under the same Windows user. Test records were then removed and both environments returned to unconfigured/disconnected.
- GitHub was tested without a token and remained unconnected. Its catalog label is provider-specific. Ollama's visible local probe called the live loopback HTTP endpoint and observed 3 models; no model inference was invoked.
- Screenshots and sanitized results are in `evidence/screenshots/gmail_vertical/`. They contain no OAuth client secret or access token.
