# IR Trace / OS3 correction continuation - 2026-12-14

Additive evidence pack for the canonical P1 runtime; it does not replace the earlier IR L2 / OS3 pack.

Consolidated targeted regression: **101 tests and 24 subtests passed; 0 failures; 0 skips**. Exact command and scope are in `RESULTS.json`.

Three independent negative tests cover arbitrary provenance remaining unqualified, rehashed declarations not promoted to observed, and incompatible primitive/producer claims. Chronology distinguishes pre-capture, during-execution, and post-capture records. AST and bytecode structure distinguish statically identified branches/loops from observed branches/iterations.

P1 verifies IR, constructs a structural projection of typed nodes or ordered events, and forwards the structure through the existing OSTradClient. The historical OS3 reverse endpoint is text-oriented. Loopback success proves communication and advisory projection only, not structural inversion by OS3.

Historical readonly ingress and Lean boundary sources are included for reference. No IR token mapping to intrinsic KX108 language was inferred. KX108 mother was not modified; no action contract, ticket, PRE ALLOW, ACT, or execution was introduced.

`FREEZE=HOLD`, `RELEASE=HOLD`, `KX108_ONLY`.
