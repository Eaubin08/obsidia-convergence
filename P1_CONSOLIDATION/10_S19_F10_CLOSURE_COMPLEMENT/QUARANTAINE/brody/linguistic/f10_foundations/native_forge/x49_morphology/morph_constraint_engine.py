from __future__ import annotations
from itertools import product
from typing import Any

OPAQUE_VALUES = {"", "unknown", "unspecified", "inv", "invariant", "?"}
FEATURES = ("number", "gender", "person")


def norm_feature(value: Any) -> tuple[str | None, str]:
    """Return an explicit value or an unresolved marker; never infer a feature."""
    if value is None:
        return None, "MISSING"
    raw = str(value).strip().casefold()
    if raw in OPAQUE_VALUES:
        return None, "OPAQUE:" + (raw or "blank")
    aliases = {"singular": "sg", "plural": "pl", "masculine": "masc", "feminine": "fem", "third": "3"}
    return aliases.get(raw, raw), "ATTESTED"


def rules_for(language: str, slots: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Only relations explicitly licensed by the selected language are returned."""
    lang = language.casefold()
    rules: list[dict[str, Any]] = []
    if "determiner" in slots and "noun" in slots:
        rules.append({"id": f"{lang.upper()}_DETERMINER_NOUN_NUMBER", "left": "determiner", "right": "noun", "features": ["number"]})
        if lang == "fr":
            rules.append({"id": "FR_DETERMINER_NOUN_GENDER", "left": "determiner", "right": "noun", "features": ["gender"]})
    if lang == "fr" and "noun" in slots:
        for role in sorted(slots):
            if role.startswith("adjective"):
                rules.append({"id": "FR_NOUN_ADJECTIVE_AGREEMENT", "left": "noun", "right": role, "features": ["number", "gender"]})
    # English attributive adjectives do not inherit French gender/number agreement.
    if "subject" in slots and "verb" in slots:
        rules.append({"id": f"{lang.upper()}_SUBJECT_VERB_NUMBER", "left": "subject", "right": "verb", "features": ["number"]})
        rules.append({"id": f"{lang.upper()}_SUBJECT_VERB_PERSON", "left": "subject", "right": "verb", "features": ["person"]})
    return rules


def compose_constraints(
    slots: dict[str, list[dict[str, Any]]],
    rules: list[dict[str, Any]],
    expected: dict[str, dict[str, str]] | None = None,
    candidate_budget: int = 4096,
) -> dict[str, Any]:
    """Filter only explicit contradictions; retain all compatible alternatives.

    ``inv`` and empty traits remain unresolved. This function never chooses a candidate.
    ``expected`` is an independently generated target constraint, not parser output.
    """
    expected = expected or {}
    empty = [role for role, values in slots.items() if not values]
    if empty:
        return {"status": "INSUFFICIENT_EVIDENCE", "reason": "NO_LEXICAL_CANDIDATE", "missing_roles": empty,
                "candidate_product": 0, "compatible_configurations": [], "selected": None,
                "feature_domains": {}, "constraint_rows": []}
    roles = list(slots)
    product_size = 1
    for role in roles:
        product_size *= len(slots[role])
    if product_size > candidate_budget:
        return {"status": "TRUNCATED_HOLD", "reason": "CANDIDATE_BUDGET_EXCEEDED", "missing_roles": [],
                "candidate_product": product_size, "compatible_configurations": [], "selected": None,
                "feature_domains": {}, "constraint_rows": []}

    constraints: list[dict[str, Any]] = []
    for rule in rules:
        if rule["left"] not in slots or rule["right"] not in slots:
            continue
        for feature in rule["features"]:
            constraints.append({"rule_id": rule["id"], "left": rule["left"], "right": rule["right"], "feature": feature})
    for role, features in expected.items():
        if role not in slots:
            continue
        for feature, value in features.items():
            norm, kind = norm_feature(value)
            if norm is not None:
                constraints.append({"rule_id": "AST_INDEPENDENT_TARGET", "left": role, "right": "__expected__", "feature": feature, "expected": norm})
            else:
                constraints.append({"rule_id": "AST_TARGET_UNRESOLVED", "left": role, "right": "__expected__", "feature": feature, "expected": None, "opaque": kind})

    viable: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for combo in product(*(slots[r] for r in roles)):
        chosen = dict(zip(roles, combo))
        failed: list[dict[str, Any]] = []
        unresolved: list[dict[str, Any]] = []
        satisfied: list[dict[str, Any]] = []
        not_applicable: list[dict[str, Any]] = []
        for c in constraints:
            a = chosen[c["left"]]
            # In the attested definite-article paradigm, surface "les" is
            # gender-syncretic. The corpus row carries lemma "le"'s masculine
            # trait; that lemma trait is not gender evidence for plural "les".
            plural_definite_article_syncretism = (
                c.get("rule_id") == "FR_DETERMINER_NOUN_GENDER"
                and norm_feature(a.get("number"))[0] == "pl"
                and a.get("lemma", "").casefold() == "le"
                and a.get("surface_form", "").casefold() == "les"
                and a.get("pos") == "other"
            )
            if plural_definite_article_syncretism:
                not_applicable.append({**c, "reason": "PLURAL_DETERMINER_GENDER_NOT_SURFACE_MARKED",
                                       "surface": a.get("surface_form", "")})
                continue
            av, ak = norm_feature(a.get(c["feature"]))
            if c.get("right") == "__expected__":
                ev = c.get("expected")
                if ev is not None and av is not None:
                    (satisfied if av == ev else failed).append({**c, "observed": av, "expected": ev})
                else:
                    unresolved.append({**c, "observed": av, "observed_state": ak, "expected": ev})
                continue
            b = chosen[c["right"]]
            bv, bk = norm_feature(b.get(c["feature"]))
            if av is not None and bv is not None:
                (satisfied if av == bv else failed).append({**c, "left_value": av, "right_value": bv,
                                                               "left_source": a.get("source_id"), "right_source": b.get("source_id")})
            else:
                unresolved.append({**c, "left_value": av, "left_state": ak, "right_value": bv, "right_state": bk,
                                   "left_source": a.get("source_id"), "right_source": b.get("source_id")})
        config = {role: chosen[role].get("candidate_id") for role in roles}
        if failed:
            rejected.append({"configuration": config, "contradictions": failed})
        else:
            viable.append({"configuration": config, "satisfied": satisfied, "unresolved": unresolved,
                           "not_applicable": not_applicable})

    if not viable:
        status = "CONTRADICTION"
        domains: dict[str, Any] = {}
    else:
        domains = {}
        for role in roles:
            domains[role] = {}
            for feature in FEATURES:
                vals, opaque = set(), set()
                for cfg in viable:
                    candidate_id = cfg["configuration"][role]
                    candidate = next(c for c in slots[role] if c.get("candidate_id") == candidate_id)
                    val, state = norm_feature(candidate.get(feature))
                    if val is not None: vals.add(val)
                    elif state != "MISSING": opaque.add(state)
                domains[role][feature] = {"values": sorted(vals), "unresolved_present": bool(opaque or any(
                    norm_feature(next(c for c in slots[role] if c.get("candidate_id") == cfg["configuration"][role]).get(feature))[0] is None
                    for cfg in viable)), "opaque_states": sorted(opaque)}
        distinct_configs = {json_key(v["configuration"]) for v in viable}
        any_unresolved = any(v["unresolved"] for v in viable)
        if any_unresolved:
            status = "COMPATIBLE_UNDERDETERMINED"
        elif len(distinct_configs) > 1:
            status = "AMBIGUOUS_COMPATIBLE"
        else:
            status = "COMPATIBLE_UNIQUE_CONFIGURATION"
    return {"status": status, "reason": "EXPLICIT_CONSTRAINT_INTERSECTION", "missing_roles": [],
            "candidate_product": product_size, "compatible_configurations": viable, "rejected_configurations": rejected,
            "selected": None, "feature_domains": domains, "constraint_rows": constraints}


def json_key(value: Any) -> str:
    import json
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
