from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_product_translator_v1 import translate_product_request
from obsidia_ir_l2_v1 import decode_ir_to_value
from obsidia_governance_cli_v1 import dispatch_command


def _request(domain="facility_ops", operation="inspect_asset"):
    return {
        "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
        "request_id": "demo-request-01",
        "domain": domain,
        "intent": "record an asset reading",
        "operation": operation,
        "actor_ref": "client:actor:7",
        "organization_ref": "client:org:3",
        "operation_payload": {
            "metric_name": "temperature",
            "value": 19.5,
            "unit": "degC",
            "evidence": "client:evidence:reading-1",
            "reported_unit": "degC",
            "normalized_unit": "degC",
        },
        "evidence_refs": ["client:evidence:reading-1"],
        "purpose": "maintenance review",
        "jurisdiction_ref": "client:site:3",
    }


def _contract(domain="facility_ops", operation="inspect_asset"):
    return {
        "schema": "OBSIDIA_UDIP_DOMAIN_CONTRACT_V1",
        "contract_ref": f"client:contract:{domain}:v1",
        "version": "1",
        "domain_id": domain,
        "operation": operation,
        "bindings": {
            "metric": "operation_payload.metric_name",
            "value": "operation_payload.value",
            "unit": "operation_payload.unit",
            "evidence_ref": "operation_payload.evidence",
        },
        "required_payload_fields": ["metric_name", "value", "unit", "evidence"],
        "consistency_groups": [[
            "operation_payload.unit", "operation_payload.reported_unit",
            "operation_payload.normalized_unit",
        ]],
    }


def _context():
    return {
        "actor_ref": "client:actor:7", "declared_identity_ref": "client:actor:7",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "maintenance_reviewer", "active_hat_ref": "client:hat:review",
        "jurisdiction_ref": "client:site:3", "domain_ref": "facility_ops",
        "requested_action_ref": "inspect_asset", "capability_ref": "client:capability:observe",
        "habilitation_ref": "client:mandate:pending", "provenance_ref": "client:source:1",
        "information_class": "WORK_PRODUCT", "purpose_ref": "maintenance review",
        "obligation_refs": ["obligation:record-source"], "limit_refs": ["limit:no-write"],
        "competent_authority_ref": "client:authority:declared",
        "evidence_refs": ["client:evidence:reading-1"],
    }


def _run(request=None, contract=None, context=None):
    return translate_product_request(
        request=_request() if request is None else request,
        domain_contract=_contract() if contract is None else contract,
        organization_context=_context() if context is None else context,
    )


def test_known_domain_translation_preserves_units_sources_and_stays_unqualified():
    result = _run()
    assert result["status"] == "PRODUCT_TRANSLATION_CANDIDATE"
    assert result["canonical_observation"] == {
        "domain": "facility_ops", "metric": "temperature", "value": 19.5,
        "unit": "degC", "evidence_ref": "client:evidence:reading-1",
    }
    assert decode_ir_to_value(result["structural_ir"]) == _request()
    assert decode_ir_to_value(result["os4_input_ir"]) == result["canonical_observation"]
    assert result["translation_trace"]["source_units_preserved"] is True
    assert result["translation_trace"]["domain_contract_authenticity"] == "UNVERIFIED_CALLER_DECLARATION"
    assert result["translation_stages"]["B_SEMANTIC_QUALIFICATION"] == "NOT_ESTABLISHED"
    assert result["translation_trace"]["transformation"]["causal_uniqueness"] == "NOT_ESTABLISHED"
    assert result["organization_context"]["status"] == "CONTEXT_STRUCTURE_VALID_UNQUALIFIED"
    assert result["native_consumer_result"]["kx108_gate"] == "HOLD"
    assert result["decision_authority"] == "KX108_ONLY"
    assert result["execution_authorized"] is False


def test_external_domain_uses_explicit_contract_without_global_domain_rules():
    request = _request(domain="external_energy")
    contract = _contract(domain="external_energy")
    result = _run(request, contract)
    assert result["status"] == "PRODUCT_TRANSLATION_CANDIDATE"
    assert result["canonical_observation"]["domain"] == "external_energy"
    assert result["native_consumer_result"]["decision_authority"] == "KX108_ONLY"


def test_unknown_domain_without_contract_holds_and_keeps_canonical_request():
    result = translate_product_request(
        request=_request(domain="unknown_domain"), domain_contract=None,
        organization_context=_context(),
    )
    assert result["status"] == "HOLD"
    assert result["reason"] == "DOMAIN_CONTRACT_REQUIRED"
    assert result["canonical_operation"]["domain_ref"] == "unknown_domain"
    assert result["execution_authorized"] is False


def test_contract_consistency_conflict_holds():
    request = _request()
    request["operation_payload"]["normalized_unit"] = "fahrenheit"
    result = _run(request)
    assert result["reason"].startswith("DOMAIN_CONTRACT_CONTRADICTION:")
    assert result["execution_authorized"] is False


def test_missing_contract_input_holds_with_exact_missing_field():
    request = _request()
    del request["operation_payload"]["metric_name"]
    result = _run(request)
    assert result["reason"] == "DOMAIN_OPERATION_FIELDS_MISSING:metric_name"


def test_authority_injection_in_request_is_rejected():
    request = _request()
    request["operation_payload"]["authorization"] = "ALLOW"
    result = _run(request)
    assert result["status"] == "HOLD"
    assert result["reason"] == "PRODUCT_REQUEST_AUTHORITY_FIELD_FORBIDDEN"
    assert decode_ir_to_value(result["structural_ir"]) == request


def test_cli_product_translate_routes_into_native_readonly_consumer():
    result = dispatch_command("product-translate", payload={
        "request": _request(), "domain_contract": _contract(),
        "organization_context": _context(),
    })
    assert result["status"] == "PRODUCT_TRANSLATION_CANDIDATE"
    assert result["translation_trace"]["consumer"] == "OS4_SIGMA_READONLY_V1"
    assert result["native_consumer_result"]["execution_authorized"] is False


def test_product_translate_stdin_process_returns_structured_candidate():
    target = ROOT / "obsidia_governance_cli_v1.py"
    payload = {"request": _request(), "domain_contract": _contract(),
               "organization_context": _context()}
    proc = subprocess.run(
        [sys.executable, "-B", str(target), "product-translate", "--stdin"],
        input=json.dumps(payload), capture_output=True, text=True, timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "PRODUCT_TRANSLATION_CANDIDATE"
    assert result["translation_trace"]["consumer"] == "OS4_SIGMA_READONLY_V1"


def test_context_must_match_declared_request_actor_and_jurisdiction():
    context = _context()
    context["jurisdiction_ref"] = "client:site:other"
    result = _run(context=context)
    assert result["status"] == "HOLD"
    assert result["reason"] == "ORGANIZATION_CONTEXT_REQUEST_BINDING_MISMATCH:jurisdiction_ref"


def test_invalid_organization_context_holds_before_domain_consumer():
    result = _run(context={"organization_ref": "caller:org"})
    assert result["status"] == "HOLD"
    assert result["reason"].startswith("ORGANIZATION_CONTEXT_HOLD:")
