# Codex 1 mathematical constraint campaign matrix

| Area | Evidence | Status | Limit |
|---|---|---|---|
| Typed anti-unification | 21/21 targeted tests | TESTED | observed host kinds are not native type proofs |
| Relational arity | `arity = length(parameter_types)` matcher counterexamples | CANDIDATE TESTED | induced from finite examples |
| COM identity | 10,147 type descriptors; 3,354 null GUID fallbacks; 76 repeated-GUID scoped fallbacks | PROFILE ANALYZED | 43 repeated identical records; 0 conflicting identities after scoped fallback |
| COM method forms | 60,095 descriptors; whole-library holdout is recorded in JSON | PROFILE TESTED | recurrence is not a validity law |
| WinRT | 30,263 methods, deterministic assembly holdout | PROFILE TESTED | no class activation or method invocation |
| GObject/GI | 21 namespaces / 560 callable descriptors in prior extracted corpus | PROFILE TESTED | metadata only |
| D-Bus | 34 base + 12 nested signatures across byte orders; 46 intrinsic reconstructions | NATIVE PROFILE TESTED | local Gio only, no bus traffic |
| GTK4/AT-SPI | entry, check button, dropdown, list, button; observed action and state transition | LAB QUALIFIED | WSLg, no persistent widget identity |
| Codex2 predicates | exact archived evaluator loaded after SHA/CRC verification | INTEROPERABILITY TESTED | unsupported fragments remain UNKNOWN |
| Lean | four historical bit-list/Fin bridge theorems replayed with warnings as errors | PASS | two use `propext, Quot.sound`; no Python/runtime correspondence theorem |

Junit: targeted 21/21; consolidated selected suites 73/73.

`KX108_ONLY`; `FREEZE=HOLD`; `RELEASE=HOLD`. No commit or push.
