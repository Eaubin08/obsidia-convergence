# BUILD02 limitations

- C1 remains unchanged. BUILD02 uses an additive extension bound to the exact C1 organization and snapshot hash. It does not reconstruct Company Model or claim that extension references were admitted into C1.
- Actor references are not civil, legal, employee, agent-provider or machine identities. Identity states are limited to `DECLARED` and `UNKNOWN`; this runtime pass does not authenticate identity.
- The existing Obsidure machine identity inspector is read-only and expressly reports `machine_identity_attested=false` and `responsible_person_authenticated=false`. BUILD02 does not treat its registry shape check as authentication.
- Employment, executive, administrator, provider, membership and external relationships are declarative labels. They do not establish legal status or authority.
- Units, function references, responsibilities and local resources are additive declarations. Scope semantics and organization ownership require external evidence where relevant.
- Mission and contract are opaque references in the extension and are not lifecycle-integrated. A responsibility label is not a legal determination.
- Temporal status uses only the explicit reference time supplied to the profile. It does not cause activation, suspension, expiry or revocation in a canonical store.
- The native candidate binding requires a supplied parent candidate, C1 role node and unique HAS_ROLE edge, a natural-person actor reference, matching declared relationship, matching assignment digest, a current declared assignment and a bounded validity interval. BUILD02 never creates the parent. Synthetic tests use a native-prepared candidate fixture without registration or signature.
- The native candidate result remains unauthenticated and unregistered. C655, C675 and C875 are not called by BUILD02.
- Only `UNIT_PARENT_OF_UNIT` has a cycle prohibition because that relation explicitly denotes parenthood. Reporting, supervision, coordination and general assignments are not forced into a tree.
- Explicit expected functions can report no in-effect actor. BUILD02 does not infer a function inventory or completeness denominator when no expectation is supplied.
- No administrative product CLI view was added. The new read-only query functions are ready for a later consumer integration.
