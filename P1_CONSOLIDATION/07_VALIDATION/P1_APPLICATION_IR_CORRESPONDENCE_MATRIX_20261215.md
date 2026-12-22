# Application model to historical IR correspondence matrix

| Source structure | IR candidate token(s) | Epistemic status | Restriction |
|---|---|---|---|
| Type/interface declaration | STATE, VALUE | DECLARED_NOT_INSTANTIATED | Preserves native type identifiers; no semantic inference |
| Method/member signature | CALL; VALUE for parameter descriptors; RETURN for return signature | DECLARED_NOT_EXECUTED | Not an observed invocation |
| Property with getter/setter metadata | VALUE, READ, WRITE | DECLARED_NOT_EXECUTED | No property read/write performed by metadata reader |
| D-Bus signal declaration | EVENT | EVENT_DECLARED_NOT_OBSERVED | Synthetic lab separately observed one CountChanged signal |
| ETW provider manifest event | EVENT | EVENT_DESCRIPTOR_DECLARED_NOT_OBSERVED | Provider/event descriptor metadata only; no event instance captured |
| AT-SPI accessible snapshot | STATE, VALUE, FLOW for native relation records, TIME for monotonic capture | NATIVE_ATSPI_TREE_OBSERVED | Empty desktop in this run; advertised actions remain AVAILABLE_NOT_INVOKED |
| UIA control pattern | CALL | AVAILABLE_NOT_INVOKED | Pattern exposure is not invocation |
| D-Bus lab method call and result | CALL, RETURN, EVENT, STATE | LAB_INVOCATION_OBSERVED / NATIVE_METHOD_RETURN_OBSERVED / NATIVE_SIGNAL_OBSERVED / NATIVE_PROPERTY_READ_OBSERVED | One controlled synthetic service only |

COND, LOOP, ERROR, and WRITE-as-observed-mutation are not fabricated where these model sources do not provide such evidence. Alphabet remains the historical 12 tokens; operation-graph schema remains explicitly a P1 candidate.

## IR sufficiency counterexamples

Counterexamples distinguish equal-valued native types, equal-property entities, homonymous methods, declared vs invoked operations, event declarations vs instances, containment vs dependency, reference vs copy, capture order vs causality, sync vs async, and constraints vs runtime conditions. Token-only sequences lose some of these distinctions; the current candidate graph retains them using `node_kind`, typed payload, source reference, epistemic status and relation labels. This identifies grammar/type/relation/complement questions; it does not prove a new primitive necessary.
