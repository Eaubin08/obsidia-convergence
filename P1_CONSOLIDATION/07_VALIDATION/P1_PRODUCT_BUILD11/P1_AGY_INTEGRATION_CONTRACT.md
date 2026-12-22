# BUILD11 native response contract for AGY

Schema: `P1_NATIVE_OPERATION_RESPONSE_V1` (additive, no change to BUILD07–10 identifiers).

The native response exposes `requested_action`, `subject`, `available_capabilities`, `missing_data`, `prepared_operations`, `technical_results`, `restrictions`, `decision`, `reason_codes`, `admissible_next_actions`, and `proof_refs`. Each item carries `status` and provenance. Decision values are native outputs only; consumers must display them without recomputing applicability or authority. A candidate constitutional link is not an evaluated applicability result.

Separate `business_result`, `technical_detail`, `evidence`, and `native_decision`. Preserve the source receipt unchanged. Missing authority or evidence is returned as HOLD/NOT_GRANTED with the native reason; frontends cannot promote it. This contract does not confer action rights or authorize effects.
