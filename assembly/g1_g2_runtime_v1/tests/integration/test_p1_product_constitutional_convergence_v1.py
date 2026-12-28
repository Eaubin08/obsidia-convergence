from obsidia_product_constitutional_convergence_v1 import link_operation, validate_evidence_index


def test_evidence_index_keeps_source_provenance_and_unknown_status():
    rows = [{"canonical_id": "ART-1", "status": "DOCUMENTED_ONLY", "source_refs": ["src:sha256:abc"]}]
    result = validate_evidence_index(rows)
    assert result["valid"] is True
    assert result["authority"] == "NONE"
    assert result["constitutional_meaning_evaluated"] is False


def test_evidence_index_rejects_duplicate_ids_and_missing_sources():
    rows = [
        {"canonical_id": "ART-1", "status": "DOCUMENTED_ONLY", "source_refs": ["src:a"]},
        {"canonical_id": "ART-1", "status": "FUNCTIONALLY_DEMONSTRATED", "source_refs": []},
    ]
    result = validate_evidence_index(rows)
    assert result["valid"] is False
    assert {e["reason"] for e in result["errors"]} == {"CANONICAL_ID_DUPLICATED", "SOURCE_REFERENCE_MISSING"}


def test_operation_links_only_explicit_references_and_never_rules_on_applicability():
    dispositions = [{"canonical_id": "ART-1", "status": "DOCUMENTED_ONLY", "source_refs": ["src:a"]}]
    capabilities = [{"capability_id": "CAP-1", "declared_constitutional_refs": ["ART-1"]}]
    result = link_operation(
        operation={"operation_id": "op-lab", "declared_constitutional_refs": ["ART-1", "ART-404"]},
        dispositions=dispositions,
        product_capabilities=capabilities,
    )
    assert result["status"] == "CANDIDATE_LINKAGE_ONLY"
    assert [x["linkage_status"] for x in result["links"]] == ["EXPLICIT_REFERENCE_FOUND", "REFERENCE_UNRESOLVED"]
    assert result["constitutional_applicability"] == "NOT_EVALUATED"
    assert result["authorizing"] is False
    assert result["execution_requested"] is False


def test_invalid_operation_cannot_create_linkage_or_authority():
    result = link_operation(operation={}, dispositions=[], product_capabilities=[])
    assert result["status"] == "REJECTED"
    assert result["authorizing"] is False

