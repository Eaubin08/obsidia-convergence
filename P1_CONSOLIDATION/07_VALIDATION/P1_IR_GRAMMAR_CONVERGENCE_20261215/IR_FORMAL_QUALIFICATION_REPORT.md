# Formal qualification of the IR candidate

## Scope

Lean 4.36.0 candidate model compiled with `-DwarningAsError=true`. It does not modify the historical alphabet or Kernel Language/KX108 contracts. Eight lemmas cover scoped identity, epistemic phases, bounded ADD/SUB distinctions, typed composition, observed causal endpoints, and bounded-term roundtrip.

## Result

Strict compilation: PASS. The final source contains no `sorry`. `#print axioms` shows no axioms for scoped identity, phase distinction, or bounded-term roundtrip. Other equality/proposition lemmas depend on Lean standard axioms (`propext`; the ADD/SUB theorem also reports `Classical.choice` and `Quot.sound`). This formal model does not qualify the Python runtime.

Python grammar tests are distinct from the Lean proof. The D-Bus roundtrip is one structural candidate profile using the P1 XML constructor and Gio parser, with no method invocation or object creation. Compilation, hashes and roundtrips do not establish external authenticity or behavioral equivalence.

## Obligations F-01 to F-12

See `IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json`. F-03 (generic loss calculus), F-04 (runtime binding proof), F-05 (general inverse classes), and F-10 (async/lifecycle producer profile) remain open.
