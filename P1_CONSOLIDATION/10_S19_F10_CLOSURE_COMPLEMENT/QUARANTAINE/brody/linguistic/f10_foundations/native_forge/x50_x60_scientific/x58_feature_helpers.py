from __future__ import annotations
from collections import defaultdict
from .. import x36_cross_scorer as scorer
def chains_by_head(analysis: dict) -> dict[tuple[int, int], list[dict]]:
    result: dict[tuple[int, int], list[dict]] = defaultdict(list)
    tokens = {t.get("id"): t for t in analysis.get("tokens", []) if t.get("id")}
    for group in analysis.get("groups", []):
        if group.get("kind") not in {"VP", "VERBAL_CHAIN"}:
            continue
        head = scorer._predicate_head(group, tokens)
        if head:
            result[tuple(head)].append(group.get("verbal_chain") or {})
    return result


def candidate_lemmas(chain: dict) -> set[str]:
    values = set()
    for slot in ("lexical_part", "finite_verb", "finite_auxiliary", "middle_auxiliary"):
        item = chain.get(slot) or {}
        if item.get("lemma"):
            values.add(str(item["lemma"]).casefold())
        values.update(str(x).casefold() for x in item.get("lemma_candidates", ()) if x)
        for field in ("morphological_analyses", "analyses"):
            values.update(str(x.get("lemma")).casefold() for x in item.get(field, ()) if x.get("lemma"))
    return values
