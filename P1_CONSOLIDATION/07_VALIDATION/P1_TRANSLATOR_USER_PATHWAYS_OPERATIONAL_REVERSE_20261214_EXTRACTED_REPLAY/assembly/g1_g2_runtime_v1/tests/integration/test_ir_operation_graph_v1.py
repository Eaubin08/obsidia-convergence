from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest
import json

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_ir_l2_v1 import IR_TOKENS
from obsidia_ir_operation_graph_v1 import (
    IROperationGraphError, operation_graph_to_trace, trace_to_operation_graph,
    verify_ir_operation_graph,
)
from obsidia_ir_trace_v1 import encode_trace_events


def test_all_historical_primitives_survive_reversible_operation_graph_projection():
    events = [
        {"primitive": token, "source_ref": f"lab:primitive:{token}",
         "payload": {"declared_token": token, "sample": 1},
         "capture": "UNQUALIFIED_LAB_FIXTURE"}
        for token in sorted(IR_TOKENS)
    ]
    trace = encode_trace_events(events, source_ref="lab:operation-graph")
    graph = trace_to_operation_graph(trace)
    restored = operation_graph_to_trace(graph)
    result = verify_ir_operation_graph(graph)
    assert restored == trace
    assert set(result["primitives"]) == IR_TOKENS
    assert result["order_is_causality"] is False
    assert result["execution_performed"] is False
    assert all(node["epistemic_status"] == "UNQUALIFIED_PROVENANCE"
               for node in graph["nodes"])
    assert all(edge["causal"] is False for edge in graph["relations"])


def test_operation_graph_roundtrip_preserves_ir_hash_and_does_not_run_write_or_call():
    trace = encode_trace_events([
        {"primitive": "CALL", "source_ref": "client:call",
         "payload": {"operation": "write-file", "execution": "not requested"},
         "capture": "CLIENT_DECLARATION"},
        {"primitive": "WRITE", "source_ref": "client:write",
         "payload": {"target": "lab:only", "value": "candidate"},
         "capture": "CLIENT_DECLARATION"},
        {"primitive": "RETURN", "source_ref": "client:return",
         "payload": {"status": "declared-result"},
         "capture": "CLIENT_DECLARATION"},
    ], source_ref="client:operation-description")
    graph = trace_to_operation_graph(trace)
    assert operation_graph_to_trace(graph)["ir_sha256"] == trace["ir_sha256"]
    assert verify_ir_operation_graph(graph)["execution_performed"] is False


def test_operation_graph_matches_candidate_json_schema():
    import jsonschema

    trace = encode_trace_events([
        {"primitive": "EVENT", "source_ref": "lab:event", "payload": {},
         "capture": "UNQUALIFIED_LAB_FIXTURE"}
    ], source_ref="lab:schema")
    graph = trace_to_operation_graph(trace)
    schema = json.loads((ROOT / "contracts" /
        "OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1.schema.json").read_text(
            encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(graph, schema)


@pytest.mark.parametrize("mutation", ["payload", "relations", "primitive", "order"])
def test_operation_graph_rejects_rehashed_or_unhashed_structural_tampering(mutation):
    trace = encode_trace_events([
        {"primitive": "EVENT", "source_ref": "lab:event", "payload": {},
         "capture": "UNQUALIFIED_LAB_FIXTURE"},
        {"primitive": "STATE", "source_ref": "lab:state", "payload": {},
         "capture": "UNQUALIFIED_LAB_FIXTURE"},
    ], source_ref="lab:tamper")
    graph = trace_to_operation_graph(trace)
    changed = copy.deepcopy(graph)
    if mutation == "payload":
        changed["nodes"][0]["payload"]["x"] = 1
    elif mutation == "relations":
        changed["relations"][0]["causal"] = True
    elif mutation == "primitive":
        changed["nodes"][0]["primitive"] = "EXECUTE"
    else:
        changed["nodes"].reverse()
    with pytest.raises(IROperationGraphError):
        operation_graph_to_trace(changed)
