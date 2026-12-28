# Delta implementation note (2026-12-14)

- Added `obsidia_ir_trace_v1.py`: a local-only trace profile over the existing 12-token alphabet. It captures Python `sys.setprofile` call/return, caller-visible errors, monotonic timestamps, ordered flow, and explicit app probes. Probes carry epistemic labels; declared COND/LOOP remain `DECLARED_NOT_OBSERVED`.
- Extended the existing `OSTradClient` in `periphery/agents/agent_obsidure.py`: OS Reverse uses the same client and loopback restriction; boundary responses are checked; OFFLINE and PARTIAL_BACKEND cannot be mislabeled as complete live producer responses.
- Added `project_verified_ir_to_os3_readonly`: validates structural or trace IR before using the existing client; forwards only a fixed readonly candidate summary and the digest, never the raw IR graph or executable instructions.
- Added tests for controlled state transition, profile calls/returns/errors, probe provenance, IR tampering, explicit offline fallback, remote endpoint refusal, and actual historical G575 OS3 routes in the loopback integration test.
- Updated the P1 capability matrix and checkpoint additively. Checkpoint encoding remains CP1252; historical content was not reserialized.

The local profile is not promoted as a canonical token payload contract. The source pack has an alphabet and hints, but the per-token contract schemas and referenced kernel-language source files were not present at the historical paths. COND/LOOP execution observation, production OS3 connectivity, and native KX108 action binding remain unqualified.

Qualification: 95 PASS, 24 subtests, 0 failures, 0 skips. No protected registry or KX108 mother was modified. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.
