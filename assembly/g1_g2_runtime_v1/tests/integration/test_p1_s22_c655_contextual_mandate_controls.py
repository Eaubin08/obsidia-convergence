from datetime import datetime, timedelta, timezone
import pytest
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate, review_mandate_temporal_scope
from scripts import obsidia_p1_authority_registry_extension_v1 as extension

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)

def _m(mid, holder, *, function="registrar", jurisdiction="jurisdiction:obsidia", rights=None, limits=None,
       valid_from="2026-01-01T00:00:00Z", expires="2028-01-01T00:00:00Z", validity_kind="FIXED_TERM",
       temporal_refs=None, **kw):
    return prepare_authority_mandate(mandate_id=mid, holder_id=holder, function=function, jurisdiction=jurisdiction,
        rights=rights or ["C655_REGISTER", "C655_REVIEW"], duties=["preserve_provenance"],
        limits=limits or ["no_constituent_power"], origin_authority_ref="authority:lab-root",
        source_declaration_sha256="a"*64, provenance_refs=["fixture:synthetic-lab"],
        delegable_rights=kw.pop("delegable_rights", []), delegable_functions=kw.pop("delegable_functions", None),
        delegation_conditions=["no_implicit_subdelegation"], valid_from_utc=valid_from, expires_utc=expires,
        validity_kind=validity_kind, temporal_basis_refs=temporal_refs or ["policy:lab-temporal"], **kw)

def _org(org="org:obsidia", relation="relation:employee-1", jurisdiction="jurisdiction:obsidia"):
    return {"organization_ref":org,"relationship_ref":relation,"relationship_kind":"EMPLOYMENT",
        "function_ref":"registrar","jurisdiction_ref":jurisdiction,"contract_ref":"contract:employment-1","mission_ref":None}

def _relation(status="ACTIVE", revocation=True, expiry=None):
    mandate=_m("M-ORG-EMPLOYEE","person:employee-1",rights=["C655_REGISTER"],delegable_rights=["C655_REGISTER"],
        organization_binding=_org())
    mandate["responsibilities"]=["record"]
    policy={"schema":extension.CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA,"policy_id":"policy:obsidia-employment-lab",
        "policy_version":"1","status":"LAB_ONLY","jurisdiction_refs":["jurisdiction:obsidia"],
        "function_refs":["registrar"],"principal_kinds":["individual"],
        "valid_from_utc":(NOW-timedelta(days=1)).isoformat(),"expires_utc":(NOW+timedelta(days=30)).isoformat(),
        "evidence_expression":{"all_of":["EMPLOYER_ATTESTATION"],"any_of":[]},
        "provisional":{"enabled":False,"max_duration_seconds":3600,"max_cumulative_duration_seconds":3600,
            "max_renewals":0,"allowed_operation_refs":[],"allowed_rights":[],"forbidden_operation_refs":[],
            "requires_reason":False,"requires_missing_evidence":False},"restricted_rules":[],
        "non_derogable_operation_refs":sorted(extension.NON_DEROGABLE_QUALIFICATION_OPERATIONS),
        "authority_mandate_ref":"mandate:organization-authority","authority_mandate_sha256":"b"*64,
        "policy_authentication":{"laboratory_only":True,"authorizing":False}}
    assertions=["organization_membership","function:registrar","relationship:relation:employee-1","contract:contract:employment-1"]
    ev={"evidence_ref":"evidence:employment-1","kind":"EMPLOYER_ATTESTATION","sha256":"c"*64,
        "source_ref":"org:obsidia","scope_ref":"jurisdiction:obsidia","issued_utc":(NOW-timedelta(days=1)).isoformat(),
        "expires_utc":expiry or (NOW+timedelta(days=1)).isoformat(),"issuer_authority_ref":"org:obsidia","assertion_refs":assertions}
    q=extension.prepare_contextual_qualification_request(qualification_id="qualification:employee-1",
        beneficiary_ref=mandate["holder"],stable_subject_anchor_sha256="d"*64,principal_kind="individual",
        function_ref="registrar",jurisdiction_ref="jurisdiction:obsidia",authority_origin_ref="authority:lab-root",
        mandate_id=mandate["mandate_id"],mandate_sha256=extension.validate_candidate_mandate(mandate)["mandate_sha256"],
        requested_operation_ref="C655_REGISTER",requested_rights=["C655_REGISTER"],responsibilities=["record"],
        duties=mandate["duties"],limits=mandate["limits"],qualification_reason="synthetic relation test",evidence=[ev],
        missing_evidence=[],provisional_level="NONE",risk_context_ref="risk:lab",policy=policy,
        starts_utc=(NOW-timedelta(hours=1)).isoformat(),expires_utc=(NOW+timedelta(hours=1)).isoformat(),
        obligations=["maintain relation"],prohibited_operations=["KX108_EXECUTE"],suspension_conditions=["relation suspended"],
        revocation_conditions=["employment ended"],reevaluation_conditions=["relation changed"],relationship_context=mandate["organization_binding"])["qualification"]
    review={"status":"VERIFIED_LAB_ONLY","laboratory_only":True,"evidence_ref":"evidence:employment-1","sha256":"c"*64,
        "subject_anchor_sha256":"d"*64,"scope_ref":"jurisdiction:obsidia","issuer_authority_ref":"org:obsidia",
        "issuer_jurisdiction_ref":"jurisdiction:obsidia","issuer_mandate_chain_verified":True,"issuer_mandate_sha256":"e"*64,
        "assertion_refs":assertions,"issuer_scope_refs":["jurisdiction:obsidia"],"relationship_context":mandate["organization_binding"],
        "relationship_status":status,"revocation_current":revocation,"reviewed_at_utc":NOW.isoformat()}
    return mandate,{"qualification_record":q,"qualification_policy":policy,"effective_rights":["C655_REGISTER"]},{"evidence:employment-1":review}

def test_fixed_indefinite_and_parent_child_temporal_bounds():
    fixed=_m("M-FIXED","person:fixed")
    assert review_mandate_temporal_scope(fixed,now=NOW)["valid"]
    assert "MANDATE_EXPIRED" in review_mandate_temporal_scope(fixed,now=datetime(2028,1,1,tzinfo=timezone.utc))["blockers"]
    indefinite=_m("M-OPEN","person:open",expires=None,validity_kind="INDEFINITE",temporal_refs=["policy:open-ended"])
    assert review_mandate_temporal_scope(indefinite,now=NOW)["valid"]
    assert not review_mandate_temporal_scope({**indefinite,"expires_utc":"2029-01-01T00:00:00Z"},now=NOW)["valid"]
    assert not review_mandate_temporal_scope({**indefinite,"validity_kind":None},now=NOW)["valid"]
    open_parent=_m("M-OPEN-PARENT","person:registrar",rights=["C655_REGISTER"],expires=None,
        validity_kind="INDEFINITE",delegable_rights=["C655_REGISTER"],delegable_functions=["registrar"],
        delegated_relationship_required=True,delegated_relationship_kinds=["EMPLOYMENT"],
        delegated_organization_ref="org:obsidia")
    open_child=_m("M-OPEN-CHILD","person:employee",rights=["C655_REGISTER"],expires=None,
        validity_kind="INDEFINITE",parent_mandate=open_parent,organization_binding=_org())
    assert review_mandate_temporal_scope(open_child,parent=open_parent,now=NOW)["valid"]
    parent=_m("M-PARENT","person:etienne",rights=["C655_REGISTER","C655_REVIEW"],
        delegable_rights=["C655_REGISTER","C655_REVIEW"],delegable_functions=["registrar"],delegated_relationship_required=True,delegated_relationship_kinds=["EMPLOYMENT"],delegated_organization_ref="org:obsidia")
    child=_m("M-CHILD","person:employee",rights=["C655_REGISTER"],valid_from="2026-06-01T00:00:00Z",
        expires="2027-06-01T00:00:00Z",parent_mandate=parent,organization_binding=_org())
    assert review_mandate_temporal_scope(child,parent=parent,now=NOW)["valid"]
    assert parent["rights"]==["C655_REGISTER","C655_REVIEW"] and parent["status"]=="CANDIDATE"
    too_long={**child,"expires_utc":"2029-01-01T00:00:00Z"}
    assert "CHILD_MANDATE_EXPIRY_EXCEEDS_PARENT" in review_mandate_temporal_scope(too_long,parent=parent,now=NOW)["blockers"]
    with pytest.raises(ValueError,match="CHILD_MANDATE_EXPIRY_EXCEEDS_PARENT"):
        _m("M-CHILD-OPEN","person:employee2",rights=["C655_REGISTER"],expires=None,
            validity_kind="INDEFINITE",parent_mandate=parent,organization_binding=_org(relation="relation:2"))

def test_current_relationship_departure_expiry_and_revocation_fail_closed_but_independent_hat_remains():
    m,life,reviews=_relation()
    valid=extension.review_mandate_organization_relationship(m,lifecycle=life,current_evidence_reviews=reviews,now=NOW)
    assert valid["verified"] and valid["laboratory_only"] and not valid["authorizing"]

    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
    qualification_review=extension.evaluate_contextual_qualification_request(
        life["qualification_record"],life["qualification_policy"],reviews,now=NOW,laboratory=True,
        mandate_rights=life["effective_rights"])
    validation=extension.validate_candidate_mandate(m)
    c655_record={"status":"CANDIDATE_STORED_UNANCHORED","mandate":m,
        "mandate_sha256":validation["mandate_sha256"],"mandate_validation":validation,
        "lifecycle":{**life,"lifecycle_chain_valid":True,"qualification_review":qualification_review},
        "extension_state_sha256":"f"*64,"extension_version":1,"effective_status":"CANDIDATE",
        "revocation_status":"NOT_REVOKED","effective_rights":["C655_REGISTER"],
        "qualification_state":"QUALIFIED",
        "qualification_record_sha256":extension.sha256(extension.canonical(life["qualification_record"])),
        "effective_qualification_rights":["C655_REGISTER"],"qualification_operation_refs":["C655_REGISTER"]}
    def c875(current_reviews):
        return resolve_c875_mandate_chain(mandate_records=[c655_record],c675_request=None,
            c675_anchor_verification=None,g4q_evidence=None,genesis_transition=None,origin_authority=None,
            identity=m["holder"],function=m["function"],jurisdiction=m["jurisdiction"],
            operation="C655_REGISTER",now=NOW,organization_relation_evidence_reviews=current_reviews)
    assert "C875_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED" not in c875(reviews)["blockers"]
    assert "C875_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED" in c875({})["blockers"]
    assert not extension.review_mandate_organization_relationship(m,lifecycle=life,current_evidence_reviews={},now=NOW)["verified"]
    inactive=dict(reviews["evidence:employment-1"],relationship_status="INACTIVE")
    assert not extension.review_mandate_organization_relationship(m,lifecycle=life,current_evidence_reviews={"evidence:employment-1":inactive},now=NOW)["verified"]
    assert "C875_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED" in c875({"evidence:employment-1":inactive})["blockers"]
    revoked=dict(reviews["evidence:employment-1"],revocation_current=False)
    assert not extension.review_mandate_organization_relationship(m,lifecycle=life,current_evidence_reviews={"evidence:employment-1":revoked},now=NOW)["verified"]
    assert "C875_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED" in c875({"evidence:employment-1":revoked})["blockers"]
    expired_review=dict(reviews["evidence:employment-1"],expires_utc=(NOW-timedelta(seconds=1)).isoformat())
    em,el,er=_relation(expiry=(NOW-timedelta(seconds=1)).isoformat())
    assert not extension.review_mandate_organization_relationship(em,lifecycle=el,current_evidence_reviews=er,now=NOW)["verified"]
    other=_m("M-INDEPENDENT-HAT",m["holder"],function="reviewer",jurisdiction="jurisdiction:independent",rights=["REVIEW"])
    assert other.get("organization_binding") is None and other["status"]=="CANDIDATE"


def test_article21_contextual_qualification_requires_current_scoped_evidence_and_never_activates():
    mandate, lifecycle, evidence_reviews = _relation()
    qualification = lifecycle["qualification_record"]
    policy = lifecycle["qualification_policy"]
    reviewed = extension.evaluate_contextual_qualification_request(
        qualification, policy, evidence_reviews, now=NOW, laboratory=True,
        mandate_rights=lifecycle["effective_rights"])
    assert reviewed["status"] == "QUALIFIED_CANDIDATE_LAB_ONLY"
    assert reviewed["effective_rights"] == ["C655_REGISTER"]
    assert reviewed["effective"] is False
    assert reviewed["permission_active"] is False
    assert reviewed["authorizing"] is False
    assert reviewed["decision_authority"] == "KX108_ONLY"

    missing_issuer_review = extension.evaluate_contextual_qualification_request(
        qualification, policy, {}, now=NOW, laboratory=True,
        mandate_rights=lifecycle["effective_rights"])
    assert missing_issuer_review["status"] == "UNQUALIFIED_HOLD"
    assert missing_issuer_review["effective_rights"] == []
    assert missing_issuer_review["permission_active"] is False
    assert "EMPLOYER_ATTESTATION" in missing_issuer_review["missing_evidence"]

    excessive_rights = extension.evaluate_contextual_qualification_request(
        {**qualification, "requested_rights": ["C655_REGISTER", "EXECUTE_WRITE"]},
        policy, evidence_reviews, now=NOW, laboratory=True,
        mandate_rights=lifecycle["effective_rights"])
    assert excessive_rights["status"] == "BLOCK"
    assert excessive_rights["reason"] == "QUALIFICATION_RIGHTS_EXCEED_MANDATE_OR_INVALID"

def test_partial_complete_delegation_and_no_implicit_subdelegation():
    parent=_m("M-ROOT","person:etienne",rights=["C655_REGISTER","C655_REVIEW"],delegable_rights=["C655_REGISTER","C655_REVIEW"],
        delegable_functions=["registrar"],delegated_relationship_required=True,delegated_relationship_kinds=["EMPLOYMENT"],delegated_organization_ref="org:obsidia")
    partial=_m("M-PARTIAL","person:employee",rights=["C655_REGISTER"],parent_mandate=parent,organization_binding=_org())
    full=_m("M-FULL","person:employee2",rights=["C655_REGISTER","C655_REVIEW"],parent_mandate=parent,
        organization_binding=_org(relation="relation:employee2"))
    assert review_mandate_temporal_scope(partial,parent=parent,now=NOW)["valid"]
    assert review_mandate_temporal_scope(full,parent=parent,now=NOW)["valid"]
    assert parent["rights"]==["C655_REGISTER","C655_REVIEW"]
    with pytest.raises(ValueError,match="MANDATE_RIGHTS_NOT_DELEGABLE_BY_PARENT"):
        _m("M-SUB","person:subemployee",rights=["C655_REGISTER"],parent_mandate=partial,
           organization_binding=_org(relation="relation:sub"))

    unscoped_parent=_m("M-UNSCOPED-ROOT","person:registrar",rights=["C655_REGISTER"],
        delegable_rights=["C655_REGISTER"],delegable_functions=["registrar"],
        delegated_relationship_required=True,delegated_relationship_kinds=["EMPLOYMENT"])
    with pytest.raises(ValueError,match="PARENT_DELEGATED_ORGANIZATION_SCOPE_NOT_CONFIGURED"):
        _m("M-UNSCOPED-CHILD","person:employee",rights=["C655_REGISTER"],parent_mandate=unscoped_parent,
           organization_binding=_org())

def test_client_and_obsidia_scopes_stay_separate_on_same_c655_contract():
    client=_m("M-CLIENT-ROOT","org:client",jurisdiction="jurisdiction:client",rights=["C655_REGISTER"],
        delegable_rights=["C655_REGISTER"],delegable_functions=["registrar"],delegated_relationship_required=True,delegated_relationship_kinds=["EMPLOYMENT"],delegated_organization_ref="org:client",principal_kind="ORGANIZATION",authority_family="ORGANIZATIONAL")
    child=_m("M-CLIENT-CHILD","person:client-registrar",jurisdiction="jurisdiction:client",rights=["C655_REGISTER"],
        parent_mandate=client,organization_binding=_org(org="org:client",relation="relation:client",jurisdiction="jurisdiction:client"))
    assert child["schema"]==client["schema"]=="OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1"
    assert child["parent_mandate_ref"]==client["mandate_id"]
    cross_org={**child,"organization_binding":_org(org="org:obsidia",relation="relation:other")}
    assert "CHILD_MANDATE_ORGANIZATION_SCOPE_MISMATCH" in review_mandate_temporal_scope(cross_org,parent=client,now=NOW)["blockers"]
    cross_jurisdiction={**child,"jurisdiction":"jurisdiction:obsidia"}
    assert "CHILD_MANDATE_JURISDICTION_EXCEEDS_PARENT" in review_mandate_temporal_scope(cross_jurisdiction,parent=client,now=NOW)["blockers"]
