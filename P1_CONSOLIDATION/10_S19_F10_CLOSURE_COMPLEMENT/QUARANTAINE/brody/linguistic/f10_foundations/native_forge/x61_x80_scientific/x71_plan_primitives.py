from __future__ import annotations
import json

def _shift(value, offset: int):
    if isinstance(value, dict):
        return {k: _shift(v, offset) for k, v in value.items()}
    if isinstance(value, list):
        if len(value) == 2 and all(isinstance(x, int) for x in value):
            return [value[0] + offset, value[1] + offset]
        return [_shift(x, offset) for x in value]
    return value

def _bind_surface_text(text: str, value) -> None:
    """Use exact realized source slices for every paired span/text field."""
    if isinstance(value, dict):
        for span_key, span_value in list(value.items()):
            if not span_key.endswith("_span") or not isinstance(span_value, list) or len(span_value) != 2:
                continue
            text_key = span_key[:-5] + "_text"
            if text_key not in value:
                continue
            start, end = span_value
            if not (isinstance(start, int) and isinstance(end, int) and 0 <= start <= end <= len(text)):
                raise ValueError(f"invalid source span {span_key}: {span_value}")
            value[text_key] = text[start:end]
        for child in value.values():
            _bind_surface_text(text, child)
    elif isinstance(value, list):
        for child in value:
            _bind_surface_text(text, child)

def mechanisms(tree: dict) -> set[str]:
    out = {"subject_predicate"}
    for clause in tree.get("clauses", []):
        s = clause["subject"]
        p = clause["predicate"]
        if s.get("shape") == "MODIFIED": out.add("noun_groups")
        if s.get("shape") == "PRONOUN": out.add("pronoun_syntax")
        if p.get("complement") == "OBJECT": out.add("direct_object")
        if p.get("complement") == "PP": out.add("prepositional_complement")
        if p.get("complement") == "PREDICATIVE": out.add("predicative_complement")
        if p.get("polarity") == "NEGATIVE": out.add("negation")
        if p.get("question"): out.add("interrogation")
        if p.get("aspect") != "SIMPLE": out.add("tense_aspect")
        if p.get("voice") == "PASSIVE": out.add("passive_voice")
        if s.get("number") in {"sg", "pl"}: out.add("agreement")
    if tree.get("type") in {"COORD", "SUBORD", "COORD_CHAIN", "SUBORD_CHAIN"}:
        out.add("clause_composition")
    return out

def signature(tree: dict) -> str:
    return json.dumps(tree, sort_keys=True, ensure_ascii=True, separators=(",", ":"))

