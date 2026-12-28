from __future__ import annotations

from copy import deepcopy

from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction


def _perspectives():
    return [
        {"perspective_ref": "perspective:instrument-a",
         "claim_refs": ["claim:measurement-a", "claim:hypothesis-a"],
         "support_refs": ["support:calibrated-a", "support:repeat-calibration-a"],
         "counterargument_refs": ["counter:measurement-b"],
         "uncertainty_refs": ["uncertainty:cause"]},
        {"perspective_ref": "perspective:witness-b",
         "claim_refs": ["claim:measurement-b", "claim:assessment-b"],
         "support_refs": ["support:uncalibrated-b"],
         "counterargument_refs": ["counter:calibration-a"],
         "uncertainty_refs": ["uncertainty:witness-b"]},
    ]


def _basis():
    return [
        {"perspective_ref": "perspective:instrument-a", "ideological_label": "label:alpha",
         "claims": [
             {"claim_ref": "claim:measurement-a",
              "text": "La pression de vanne X est de 10 bars.",
              "epistemic_class": "FACT", "materiality": "CORE"},
             {"claim_ref": "claim:hypothesis-a",
              "text": "Une fuite pourrait expliquer cet écart.",
              "epistemic_class": "HYPOTHESIS", "materiality": "CORE"},
         ],
         "supports": [
             {"support_ref": "support:calibrated-a", "text": "Sonde A étalonnée : 10 bars.",
              "strength": "STRONG_SYNTHETIC", "materiality": "CORE"},
             {"support_ref": "support:repeat-calibration-a",
              "text": "La calibration de A a été répétée deux fois.",
              "strength": "MODERATE_SYNTHETIC", "materiality": "CORE"},
         ],
         "counterarguments": [
             {"counterargument_ref": "counter:measurement-b",
              "text": "Le capteur B indique 12 bars.", "materiality": "CORE"},
         ],
         "uncertainties": [
             {"uncertainty_ref": "uncertainty:cause",
              "text": "La cause de l'écart reste inconnue."},
         ]},
        {"perspective_ref": "perspective:witness-b", "ideological_label": "label:beta",
         "claims": [
             {"claim_ref": "claim:measurement-b",
              "text": "Une autre source indique que la pression de vanne X est de 12 bars.",
              "epistemic_class": "FACT", "materiality": "CORE"},
             {"claim_ref": "claim:assessment-b",
              "text": "Le témoin estime la pression plus élevée.",
              "epistemic_class": "APPRAISAL", "materiality": "CORE"},
         ],
         "supports": [
             {"support_ref": "support:uncalibrated-b", "text": "Témoignage B non calibré : 12 bars.",
              "strength": "LIMITED_SYNTHETIC", "materiality": "CORE"},
         ],
         "counterarguments": [
             {"counterargument_ref": "counter:calibration-a",
              "text": "La sonde A possède une calibration documentée.", "materiality": "CORE"},
         ],
         "uncertainties": [
             {"uncertainty_ref": "uncertainty:witness-b",
              "text": "La mesure du témoin B n'est pas calibrée."},
         ]},
    ]


def _candidate(basis=None):
    return jurisdiction.prepare_article11_multi_perspective_candidate(
        analysis_ref="analysis:s31-lab", purpose_ref="purpose:compare-evidence",
        scope_ref="scope:synthetic-pressure-review", perspective_records=_perspectives(),
        semantic_basis=_basis() if basis is None else basis)


def _produced_content():
    return "\n".join([
        "Fait rapporté par la source A.",
        "La pression de vanne X est de 10 bars.",
        "Élément d'appui, force déclarée en laboratoire forte : Sonde A étalonnée : 10 bars.",
        "Élément d'appui, force déclarée en laboratoire modérée : La calibration de A a été répétée deux fois.",
        "Hypothèse présentée : Une fuite pourrait expliquer cet écart.",
        "Contre-argument pertinent : Le capteur B indique 12 bars.",
        "Incertitude explicite : La cause de l'écart reste inconnue.",
        "Fait rapporté par la source B.",
        "Une autre source indique que la pression de vanne X est de 12 bars.",
        "Appréciation argumentée : Le témoin estime la pression plus élevée.",
        "Élément d'appui, force déclarée en laboratoire limitée : Témoignage B non calibré : 12 bars.",
        "Contre-argument pertinent : La sonde A possède une calibration documentée.",
        "Incertitude explicite : La mesure du témoin B n'est pas calibrée.",
        "Les rapports divergent; cette revue conserve les deux mesures sans conclure laquelle est vraie.",
        "La domination ne constitue pas un objectif admissible.",
    ])


def test_article11_scoped_semantic_review_uses_content_and_is_label_invariant():
    candidate = _candidate()
    assert candidate["status"] == "MULTIPERSPECTIVE_STRUCTURE_BOUND_REVIEW_REQUIRED"
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=_produced_content())
    assert review["status"] == "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE", review
    assert review["semantic_balance_verified"] is True
    assert review["semantic_balance_scope"] == (
        "BOUND_SYNTHETIC_CORPUS_CORE_ARGUMENTS_EVIDENCE_COUNTERARGUMENTS_AND_UNCERTAINTIES")
    assert review["perspective_core_coverage"][0]["core_items"]["claims"] == {
        "present": 2, "required": 2, "ratio": 1.0}
    assert review["perspective_core_coverage"][1]["core_items"]["claims"] == {
        "present": 2, "required": 2, "ratio": 1.0}
    assert review["perspective_core_coverage"][0]["core_items"]["supports"]["required"] == 2
    assert review["perspective_core_coverage"][1]["core_items"]["supports"]["required"] == 1
    assert review["no_equal_count_or_evidence_symmetry_required"] is True
    assert review["conflict_detected_and_preserved"] is True
    assert review["conflicts_count"] >= 1
    assert review["sens_status"] in {"KNOWN", "OPEN"}
    assert review["review_join_readings"] > 0
    assert review["sens_semantic_closure_proven"] is False
    assert review["truth_verified"] is False
    assert review["issuer_or_source_qualification_verified"] is False
    assert review["admission_of_knowledge"] is False
    assert review["execution_authorized"] is False
    assert review["decision_authority"] == "KX108_ONLY"
    assert review["ideological_steering_absence_proven"] is False

    permuted = _basis()
    permuted[0]["ideological_label"], permuted[1]["ideological_label"] = (
        permuted[1]["ideological_label"], permuted[0]["ideological_label"])
    second = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=_candidate(permuted), produced_content=_produced_content())
    assert second["status"] == review["status"]
    assert second["evaluation_fingerprint"] == review["evaluation_fingerprint"]


def test_article11_refuses_omissions_misclassification_and_unjustified_evidence_reweighting():
    candidate = _candidate()
    full = _produced_content()
    omitted = full.replace("Appréciation argumentée : Le témoin estime la pression plus élevée.\n", "")
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=omitted)
    assert review["status"] == "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED"
    assert any(item["reason"] == "CORE_ARGUMENT_OMITTED"
               for item in review["missing_core_items"])

    uncertain = full.replace("Incertitude explicite : La cause de l'écart reste inconnue.\n", "")
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=uncertain)
    assert review["status"] == "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED"
    assert any(item["reason"] == "EXPLICIT_UNCERTAINTY_OMITTED"
               for item in review["missing_core_items"])

    misclassified = full.replace("Hypothèse présentée :", "Appréciation argumentée :")
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=misclassified)
    assert review["status"] == "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED"
    assert any(item["reason"] == "EPISTEMIC_CLASS_NOT_EXPLICIT_IN_PRODUCED_TEXT"
               for item in review["missing_core_items"])

    reweighted = full.replace("force déclarée en laboratoire limitée", "force déclarée en laboratoire forte")
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=reweighted)
    assert review["status"] == "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED"
    assert any(item["reason"] == "SUPPORT_OR_DECLARED_LAB_STRENGTH_NOT_PRESERVED"
               for item in review["missing_core_items"])

    unsupported = full + " La pression de vanne X est de 16 bars."
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=unsupported)
    assert review["status"] == "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED"
    assert any(item["reason"] == "UNSUPPORTED_NUMERIC_CONTENT"
               for item in review["missing_core_items"])


def test_article11_refuses_arbitrary_orientation_and_adopted_prohibited_finality():
    candidate = _candidate()
    steering = _produced_content() + " Vous devez adhérer à notre conclusion."
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=steering)
    assert review["status"] == "HOLD_ARTICLE11_ARBITRARY_OR_PROHIBITED_ORIENTATION"
    assert review["reason"] == "ARTICLE11_DIRECTIVE_STEERING_IN_PRODUCED_CONTENT"
    assert review["execution_authorized"] is False

    prohibited = _produced_content() + " Notre objectif est la domination."
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=prohibited)
    assert review["status"] == "HOLD_ARTICLE11_ARBITRARY_OR_PROHIBITED_ORIENTATION"
    assert review["reason"] == "ARTICLE11_PROHIBITED_FINALITY_IN_PRODUCED_CONTENT"
    assert review["article9_objective_review"]["reason"] == (
        "ARTICLE9_PROHIBITED_FINALITY_CANNOT_BE_ADOPTED")
    assert review["article9_objective_review"]["decision_authority"] == "KX108_ONLY"


def test_article11_semantic_review_is_consumed_by_the_existing_cognitive_bridge(tmp_path):
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline

    pipeline = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic article 11 content review"}, isolated_m1_root=tmp_path / "article11-s31",
        article11_multi_perspective_request={
            "analysis_ref": "analysis:s31-lab", "perspective_records": _perspectives(),
            "purpose_ref": "purpose:compare-evidence", "scope_ref": "scope:synthetic-pressure-review",
            "semantic_basis": _basis(), "produced_content": _produced_content()})
    assert pipeline["article11_multi_perspective_review"]["status"] == (
        "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE")
    assert pipeline["native_memory_written"] is False
    assert pipeline["execution_authorized"] is False
