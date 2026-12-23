
import hashlib
import json


def _source_sha(text):
    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def _core_sha(analysis):
    core = {
        key: analysis.get(key)
        for key in (
            "tokens",
            "groups",
            "dependencies",
            "agreements",
        )
    }

    return hashlib.sha256(
        json.dumps(
            core,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()



from copy import deepcopy

from .x66_clause_scope import (
    coordination_groupings,
)

from .x68_reference_candidates import (
    antecedent_candidates,
    anchor_voice_alternatives,
)


def enrich_structural_analysis(text, analysis):

    if not isinstance(analysis, dict):
        raise TypeError("P1_ANALYSIS_REQUIRED")

    if not isinstance(text, str):
        raise TypeError("SOURCE_TEXT_REQUIRED")

    groups = analysis.get("groups", [])
    tokens = analysis.get("tokens", [])
    dependencies = analysis.get("dependencies", [])

    if not all(
        isinstance(value, list)
        for value in (groups, tokens, dependencies)
    ):
        raise TypeError("P1_COLLECTION_INVALID")

    result = deepcopy(analysis)

    previous_projection = analysis.get(
        "x66_x68_projection", {}
    )

    if (
        previous_projection.get("projection_version")
            == "X68_NATIVE_V2"
        and previous_projection.get("source_sha256")
            == _source_sha(text)
        and previous_projection.get("core_sha256")
            == _core_sha(analysis)
        and previous_projection.get("status")
            == "AVAILABLE"
    ):
        return result


    if (
        len(text) > 65536
        or len(groups) > 4096
        or len(tokens) > 8192
        or len(dependencies) > 16384
    ):
        result["x66_x68_projection"] = {
            "status": "HOLD",
            "reason": "PROJECTION_BUDGET_EXCEEDED",
        }

        return result

    stages = {}

    def execute(name, compute):

        try:

            value = compute()

            if not isinstance(value, list):
                raise TypeError("PROJECTION_LIST_REQUIRED")

            stages[name] = {
                "status": "AVAILABLE",
                "count": len(value),
            }

            return value

        except Exception as exc:

            stages[name] = {
                "status": "HOLD",
                "error_type": type(exc).__name__,
                "reason": str(exc),
            }

            return None

    # X66: preserve the packed ordered forest.
    # No enumeration of every possible semantic reading.

    groupings = execute(
        "X66_COORDINATION",
        lambda: coordination_groupings(
            text,
            deepcopy(groups),
            deepcopy(dependencies),
        ),
    )

    if groupings is not None:

        if any(
            item.get("selected") is not None
            or item.get("semantic_resolution") is True
            or item.get("verified_fact") is True
            for item in groupings
        ):
            raise ValueError("X66_AUTHORITY_DIVERGENCE")

        result["coordination_groupings"] = groupings

    # X67/X68: source-bound local antecedents.
    # No implicit external context.

    references = execute(
        "X68_LOCAL_REFERENCES",
        lambda: antecedent_candidates(
            text,
            deepcopy(analysis),
        ),
    )

    if references is not None:

        if any(
            item.get("selected") is not None
            or item.get("semantic_resolution") is True
            or item.get("verified_fact") is True
            for item in references
        ):
            raise ValueError("X68_AUTHORITY_DIVERGENCE")

        result["antecedent_candidates"] = references

    # Preserve all existing alternatives, including
    # readings unrelated to passive/cոպular ambiguity.

    alternatives = execute(
        "X67_VOICE_ANCHORING",
        lambda: anchor_voice_alternatives(
            text,
            deepcopy(analysis),
        ),
    )

    if alternatives is not None:

        voice = [
            item for item in alternatives
            if item.get("kind")
                == "PASSIVE_EVENT_OR_RESULT_STATE"
        ]

        if any(
            item.get("selected") is not None
            or item.get("verified_fact") is True
            for item in voice
        ):
            raise ValueError("X67_AUTHORITY_DIVERGENCE")

        result["alternatives"] = alternatives

    if groupings is not None:

        merged_alternatives = [
            item
            for item in result.get("alternatives", [])
            if item.get("kind")
                != "ORDERED_COORDINATION_GROUPINGS"
        ]

        merged_alternatives.extend(
            deepcopy(groupings)
        )

        result["alternatives"] = merged_alternatives

    # Native P1 topology must remain unchanged.

    for key in (
        "tokens",
        "groups",
        "dependencies",
        "agreements",
    ):

        if result.get(key) != analysis.get(key):
            raise ValueError(
                "CORE_P1_MUTATION:" + key
            )

    result["x66_x68_projection"] = {
        "status": (
            "AVAILABLE"
            if all(
                item["status"] == "AVAILABLE"
                for item in stages.values()
            )
            else "PARTIAL"
            if any(
                item["status"] == "AVAILABLE"
                for item in stages.values()
            )
            else "HOLD"
        ),
        "stages": stages,
        "projection_version": "X68_NATIVE_V2",
        "source_sha256": _source_sha(text),
        "core_sha256": _core_sha(analysis),
        "core_p1_preserved": True,
        "semantic_resolution": False,
        "verified_fact": False,
        "memory_write": False,
        "decision_authority": "KX108_ONLY",
    }

    return result


def enrich_native_frame(text, frame):

    from dataclasses import (
        is_dataclass,
        replace,
    )

    analysis = getattr(
        frame,
        "structural_analysis",
        None,
    )

    if not isinstance(analysis, dict):
        return frame

    enriched = enrich_structural_analysis(
        text,
        analysis,
    )

    if is_dataclass(frame):

        return replace(
            frame,
            structural_analysis=enriched,
        )

    raise TypeError(
        "UNSUPPORTED_NATIVE_FRAME_TYPE"
    )
