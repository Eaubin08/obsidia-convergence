# BUILD04 limitations

- Mission/task and capability records are an additive product declaration. C1 is unchanged; references and evidence are not authenticated by BUILD04.
- Candidate compatibility checks explicit BUILD02 assignments, declared capability references, declared unit match and explicit reference time. It does not infer professional qualification, availability, permission or authority. No ranking is emitted.
- Sequential dependencies alone produce documentary topological order and cycle diagnostics. Conditional, external and parallel semantics are not executed; workflow loop contracts were not reused.
- Resource checks use BUILD02 resource references and explicit availability observations. No capacity planning, reservation, budget estimate or economic analysis is implemented.
- Direct impact links are computed for declared mission actor, resource and unit references. Indirect impact joins to BUILD03 transitions, task dependency closure and assignment-ref impact are partial/not represented.
- A delegation parent reference is not resolved by BUILD04. Missing or unresolved parents require external/native review. The only native mandate integration exercised here is BUILD02's exact refusal for a missing explicit parent. No successful native mandate preparation was attempted because no trusted parent was provided.
- Delegation scope intersection, jurisdiction, parent rights/delegability, expiry/revocation lifecycle, capacity constraints and subdelegation depth are not resolved by BUILD04. No new lifecycle registry exists.
- Separation of duties is checked only against supplied explicit policy rows. No universal policy is imposed; no policy means UNKNOWN.
- Review dossier preparation does not call PRE, Binder, Sigma activation, C655/C675/C875, registry writers or execution. No CLI/client integration is claimed.
- Documentary profile hashes are unkeyed local hashes. They do not prove source authenticity, external trust, trusted time or anti-rollback.
- Historical anomalies remain: local C1 differs from historical C1 reference; the historical XML differs; C0/C2 artifacts were unavailable in prior qualified work; S11-S13 were not replayed. The current translator hash differs from BUILD02's recorded hash, and this pass leaves it untouched.
