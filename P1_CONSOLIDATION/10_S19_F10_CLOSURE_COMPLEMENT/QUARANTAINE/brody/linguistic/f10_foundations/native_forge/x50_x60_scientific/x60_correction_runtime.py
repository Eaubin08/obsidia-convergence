
from copy import deepcopy
import hashlib

from .. import construction

from brody.linguistic.native_grammar_correction import (
    build_grammar_correction_advisory,
)


def _sha(text):

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def _validate_text(text, language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")


def _proposal(text, proposal):

    if not isinstance(proposal, dict):
        raise TypeError("PROPOSAL_INVALID")

    span = proposal.get("span")

    if (
        not isinstance(span, (list, tuple))
        or len(span) != 2
        or any(type(v) is not int for v in span)
        or not 0 <= span[0] < span[1] <= len(text)
    ):
        raise ValueError("PROPOSAL_SPAN_INVALID")

    start, end = span

    fragment = text[start:end]

    if proposal.get("original_fragment") != fragment:
        raise ValueError("SOURCE_FRAGMENT_DIVERGENCE")

    replacement = proposal.get("replacement")

    if (
        not isinstance(replacement, str)
        or not replacement
        or len(replacement) > 1024
    ):
        raise ValueError("REPLACEMENT_INVALID")

    if replacement == fragment:
        raise ValueError("EMPTY_CORRECTION_EFFECT")

    if not proposal.get("analysis_refs"):
        raise ValueError("ANALYSIS_PROVENANCE_MISSING")

    if not proposal.get("rule_provenance"):
        raise ValueError("RULE_PROVENANCE_MISSING")

    if not proposal.get("lexical_refs"):
        raise ValueError("LEXICAL_PROVENANCE_MISSING")

    return deepcopy(proposal)


def collect_correction_evidence(
    text,
    language,
):

    _validate_text(text, language)

    advisory = build_grammar_correction_advisory(
        text,
        language=language,
    )

    if not isinstance(advisory, dict):
        raise TypeError("NATIVE_ADVISORY_INVALID")

    if advisory.get("applied") is not False:
        raise ValueError("ADVISORY_APPLICATION_FORBIDDEN")

    accepted = []
    rejected = []
    seen = set()

    for item in advisory.get("proposals", []):

        try:

            proposal = _proposal(text, item)

            identity = (
                tuple(proposal["span"]),
                proposal["replacement"],
            )

            if identity in seen:
                continue

            seen.add(identity)

            accepted.append(proposal)

        except (ValueError, TypeError) as exc:

            rejected.append({
                "proposal": item,
                "reason": str(exc),
            })

    accepted.sort(
        key=lambda p: (
            p["span"][0],
            p["span"][1],
            p["replacement"],
        )
    )

    return {
        "source_text": text,
        "source_sha256": _sha(text),
        "language": language,
        "analysis_status": advisory.get(
            "analysis_status"
        ),
        "proposals": accepted,
        "proposal_count": len(accepted),
        "rejected_proposals": rejected,
        "native_advisory": advisory,
        "applied": False,
        "selected": None,
        "global_certification": "HOLD",
    }


def x60_whole_message_correction(
    text,
    language,
):

    result = collect_correction_evidence(
        text,
        language,
    )

    return construction._envelope(
        "X60_WHOLE_MESSAGE_CORRECTION",
        result,
    )


def x60_correction_candidates(
    text,
    language,
    candidate_budget=128,
):

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 512
    ):
        raise ValueError("CANDIDATE_BUDGET_INVALID")

    evidence = collect_correction_evidence(
        text,
        language,
    )

    proposals = evidence["proposals"]

    candidates = []
    seen = set()

    def construct(edits):

        ordered = sorted(
            edits,
            key=lambda p: tuple(p["span"]),
        )

        previous_end = -1

        for proposal in ordered:

            start, end = proposal["span"]

            if start < previous_end:
                return

            previous_end = end

        candidate = text

        for proposal in reversed(ordered):

            start, end = proposal["span"]

            candidate = (
                candidate[:start]
                + proposal["replacement"]
                + candidate[end:]
            )

        digest = _sha(candidate)

        if digest in seen:
            return

        seen.add(digest)

        candidates.append({
            "candidate_text": candidate,
            "candidate_sha256": digest,
            "source_sha256": evidence["source_sha256"],
            "edits": deepcopy(ordered),
            "edit_count": len(ordered),
            "selected": False,
            "applied": False,
            "semantic_equivalence_verified": False,
        })

    # Every individual source-bound correction.

    for proposal in proposals:

        if len(candidates) >= candidate_budget:
            break

        construct([proposal])

    # Enumerate compatible combinations.
    # No ranking and no arbitrary winner.

    truncated = False

    work_budget = candidate_budget * 32

    work = 0

    stack = [(0, [])]

    while stack:

        if len(candidates) >= candidate_budget:

            truncated = True
            break

        work += 1

        if work > work_budget:

            truncated = True
            break

        index, chosen = stack.pop()

        if index == len(proposals):

            if len(chosen) > 1:
                construct(chosen)

            continue

        proposal = proposals[index]

        stack.append((index + 1, chosen))

        start, end = proposal["span"]

        compatible = all(
            end <= p["span"][0]
            or start >= p["span"][1]
            for p in chosen
        )

        if compatible:

            stack.append((
                index + 1,
                chosen + [proposal],
            ))

    return construction._envelope(
        "X60_CORRECTION_CANDIDATES",
        {
            **evidence,
            "candidates": candidates,
            "candidate_count": len(candidates),
            "candidate_budget": candidate_budget,
            "enumeration_truncated": truncated,
            "selected": None,
            "applied": False,
            "automatic_rewrite": False,
            "memory_write": False,
            "global_certification": "HOLD",
        },
    )
