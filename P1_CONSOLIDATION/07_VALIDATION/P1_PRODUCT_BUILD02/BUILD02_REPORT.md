# P1 Product BUILD02 — Actors, Assignments and Responsibilities

## Result

BUILD02 adds a read-only product extension bound by organization reference and SHA-256 to a verified Company Model C1 snapshot. It composes the unchanged BUILD01 organization profile with declared actor, unit, function, responsibility, resource, assignment, typed-relation and temporal diagnostics. It provides deterministic query functions and a guarded adapter to the existing native company-role mandate candidate preparer.

The extension does not alter C1. It is not an identity registry, employment registry, mandate registry or permission engine. Actor nature and organizational relationship are separate declarations. Neither a role nor an assignment implies permission or a mandate.

## Native contracts examined and reused

- C1 construction and `verify_company_model_snapshot_v0`: `periphery/company_model_v0.py`.
- BUILD01 `build_organization_completeness_profile`: preserved and called by composition.
- `prepare_company_role_mandate_candidate`: `scripts/obsidia_constitutional_jurisdiction_v1.py`. It requires a valid snapshot, matching organization and unique C1 `TEAM_ROLE`, exactly one organization-to-role `HAS_ROLE` edge, explicit holder/assignment/function/jurisdiction and declaration references, and a supplied parent candidate whose rights, delegation, limits and jurisdiction pass its native checks. BUILD02 forwards native refusals unchanged.
- Native Genesis `prepare_authority_mandate` is reached only through the existing company-role preparer. BUILD02 does not synthesize a parent mandate. The successful scenario G uses a synthetic parent candidate prepared by the existing native constructor solely as a test fixture; it is unauthenticated and never registered.
- C655 registration, C675 anchoring and C875 resolution were not called. `obsidure_machine_identity_registry_v1.py` was inspected; its inspection contract explicitly leaves machine identity and responsible-person authentication false, so it was not treated as an identity verifier.
- The pre-existing source manifest describes the prior C1-to-C655 candidate path and existing `organization-role-mandate` CLI operation. BUILD02 does not change or duplicate that CLI or any authority organ.
- BUILD01 provenance anomalies are retained: the current C1 module fingerprint is `26afd80795cc3711e386583479e63b87a11965ba247172310b8ae24a9bfd29a1`, different from the historical reference `a591ece9fe2e27d45167528c467f84e7d0b36f0c49776bf47884dabf14453b1e`; the C0/C1 and C2 historical objects remain unavailable; the archived administrative router `51b3e8…` differs from the local recent variant `f133223…`; and the historical XML hash mismatch remains recorded. No older source was restored. The supplied BUILD01 archive hash is verified separately in the source manifest.

## Capabilities built

- Actor declarations for natural people, legal persons, AI agents, service accounts, technical services, software, external actors and unknown nature.
- Separate, unverified relationship labels such as employment, executive, administrator and provider contract.
- Additive references for organizational units, responsibilities and resources, including C1 resource references.
- Multiple assignments per actor and multiple actors per function; explicit expected-function coverage only when supplied.
- Typed organization, unit, actor, function, role, responsibility, resource and mission-reference relations. Only the explicit `UNIT_PARENT_OF_UNIT` relation is subject to cycle refusal; reporting and coordination relations are not assumed to be trees.
- Temporal diagnostics at a required timezone-aware reference time. No system clock is read. Expiry is end-exclusive; suspension and revocation remain declared states, not canonical lifecycle events.
- Read-only queries for actors, functions, responsibilities, resources and assignments at a requested time.
- Coherence diagnostics for orphan references, duplicate identifiers, organization mismatch, unknown units/resources/roles, unsupported relations, declared unit-parent cycles, incomplete scopes and unverified evidence.

## Qualification

- BUILD02 tests: 28 passed, 0 failed, 0 skipped.
- BUILD01 regression: 20 passed, 0 failed, 0 skipped.
- Historical local suites replayed: organization intake 5, structural router 14, S22 contextual mandate controls 5; total 24 passed, 0 failed, 0 skipped.
- S11–S13 remain not replayed, preserving the BUILD01 stop line: those suites create synthetic signatures and exercise a C655 lab store. The historical 63-PASS result is not claimed as a current qualification.
- Shared-source hashes were captured before and after the final qualification; see `BUILD02_SOURCE_MANIFEST.json`.

## Demonstration

`BUILD02_EXAMPLES_INPUT.json` and `BUILD02_EXAMPLES_OUTPUT.json` contain synthetic scenarios A–H. Scenarios A–C cover multiple roles and people, a person in multiple functions, an AI agent declaration, unit and resource references, and shared function assignments. D shows orphan and incomplete references. E shows current-time-independent future and expired statuses. F separates two organization snapshots and flags a foreign-owner resource reference. G shows the explicit native candidate-preparation path with a synthetic fixture parent and no registration. H shows that an injected permission field is refused.

## Boundaries

All identity, membership, assignment, responsibility, scope, source and evidence references remain unauthenticated claims. Mission and contract references are passed only as explicit references to the native candidate-preparation contract; no mission lifecycle is integrated. No real actor data, personal data, secret, signature, network access, registry write, canonical mutation, recognition, permission, activation or execution was used.

`FREEZE=HOLD`, `RELEASE=HOLD`, `VOIE_B=HOLD`, and KX108 authority remain unchanged. No pre-existing file was modified by BUILD02. See `BUILD02_LIMITATIONS.md` and `BUILD02_NATIVE_BINDING_REPORT.json` for details.
