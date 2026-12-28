# BUILD01 limitations

- C1 represents an organization root and claim nodes for `TEAM_ROLE`, `TOOL_INSTANCE`, `PROCESS`, `RESPONSIBILITY`, `DEPENDENCY`, `SOURCE`, and `DOMAIN_BINDING`, with the contract's fixed relation kinds. It does not represent named organization type/name fields, natural or service actor identities, users, providers, role assignments, or assignment authenticity.
- C1 permits only its declared kinds and relations. The profile reports unsupported dimensions as not represented; it does not invent fields or require optional structure.
- Native verification checks contract shape, tenant consistency, root presence, unique node/relation identifiers, relation endpoints, and deterministic unkeyed hashes. It does not authenticate provenance references or evidence, prove organizational truth, or establish legitimacy.
- C1 does not define business rules for hierarchy cycles, cross-organization relation justification, role attachment requirements, or semantic contradiction resolution. BUILD01 does not invent such rules. Native contract failures are surfaced as invalid input; semantic claims outside the contract remain unknown.
- `DECLARED`, `OBSERVED_CLAIM`, `TESTED_CLAIM`, and `PROVEN_CLAIM` remain submitter claim states. A claim state or evidence reference does not make the claim independently verified.
- Permissions, candidate mandates, active mandates, delegation authority, recognition, and execution rights are not inferred. Profile completeness is documentary only.
- The current local Company Model source fingerprint differs from the supplied historical Company Model fingerprint. BUILD01 consumes the local implementation and records this provenance divergence; it does not restore or alter historical files.
- The historical router differs from the local recent router. BUILD01 does not depend on either; this divergence remains relevant to consumers that require router behavior.
- C0/C2 were not reconstructed. Their absence does not block this C1-scoped profile.
