"""Producer-backed narrow oracles for X21's ten broad HOLD families.

This registry deliberately distinguishes a testable producer subcontract from
certification of the broader family name. A family remains HOLD unless every
dimension in its declared family contract has an independent oracle.
"""

CONTRACTS = {
    "vocabulary": ("lexical_corpus.lookup_surface_form", "source_id + surface + language"),
    "morphology": ("lexical_corpus.lookup_surface_form", "all attested analyses retained"),
    "noun_groups": ("parse_utterance / parse_english_utterance", "source-bound NP span + head"),
    "objects_recipients": ("english_grammar ditransitive allowlist", "subject/theme/recipient spans"),
    "grammatical_ambiguity": ("native parser alternatives", "admissible alternatives; selected=None"),
    "pronouns_coreference": ("communication.project_communication", "candidate preservation; no identity selection"),
    "grammar_correction": ("native_grammar_correction.build_grammar_correction_advisory", "source-bound consultative proposal"),
    "idioms": ("expressive_structures.project_expressive_structures", "BLOCKED: P4 requires BRODY_STRUCTURAL_LANGUAGE_V0; X21 P1 frame is V1"),
    "discourse_context": ("communication.project_communication", "explicit context scope + KX108_ONLY boundary"),
    "native_generation": ("native_realization.realize_semantic_relation", "structured input to bounded native realization"),
}

FAMILY_CERTIFICATION = {family: "HOLD" for family in CONTRACTS}


def contract_oracle_inventory() -> dict:
    return {
        "schema": "F10_X21_HOLD_PRODUCER_CONTRACT_ORACLES_V1",
        "contracts": {name: {"producer": producer, "oracle": oracle,
                              "status": "INPUT_SCHEMA_BLOCKED" if name == "idioms" else "SCOPED_CONTRACT_ONLY",
                              "broad_family_certification": FAMILY_CERTIFICATION[name]}
                      for name, (producer, oracle) in CONTRACTS.items()},
        "notice": "Scoped API tests do not promote broad family certification.",
    }
