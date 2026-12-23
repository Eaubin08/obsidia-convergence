"""X29 independent AST-first combinatorial exam derived from X21 forge contracts.

It emits new training/validation ASTs and deeper clause compositions. The
oracle is generated from the source AST and realization metadata before any
parser invocation. Unsupported family contracts stay HOLD.
"""
from __future__ import annotations

from itertools import permutations

import argparse
import hashlib
import importlib.util
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

X45_ROOT = Path(__file__).resolve().parents[2]
X44_ROOT = X45_ROOT / "references" / "x44"
HISTORICAL_ROOT = X44_ROOT.parent
from .x39_copula import copular_clause

ROOT = X45_ROOT
OUT = X45_ROOT / "evals" / "x45" / "generated"
FAMILIES = ["vocabulary", "morphology", "conjugation", "agreement", "noun_groups",
            "subject_predicate", "objects_recipients", "prepositions_complements",
            "coordination_subordination", "active_passive", "negation_interrogation",
            "grammatical_ambiguity", "pronouns_coreference", "tense_aspect",
            "grammar_correction", "idioms", "discourse_context", "native_generation"]
HOLD = {"vocabulary", "morphology", "noun_groups", "objects_recipients",
        "grammatical_ambiguity", "pronouns_coreference", "grammar_correction",
        "idioms", "discourse_context", "native_generation"}
COMPOSABLE = ["noun_groups", "subject_predicate", "objects_recipients",
              "prepositions_complements", "active_passive", "negation_interrogation",
              "tense_aspect", "conjugation", "agreement"]
SEEDS = {"train": (944001, 944002, 944003), "validation": (944051, 944052, 944053), "x45r": (946101, 946102, 946103)}

from . import _x45r_x18_basis as forge

# X45 uses new seeds and excludes the sealed X44 generated exam.
# X18's source has a mojibake literal for this one French paradigm cell.
# Repair only the isolated generator's in-memory table from the established
# orthographic form; X18 files and corpus remain untouched.
forge.VERBS["fr"]["marcher"]["sg"] = ("marche", "a march\u00e9", "est en train de marcher", "a march\u00e9")
forge.VERBS["fr"]["marcher"]["pl"] = ("marchent", "ont march\u00e9", "sont en train de marcher", "ont march\u00e9")

# X28 adds source-realizable prenominal adjective variants to enlarge the AST
# space for noun_groups; all other families continue through the original path.
_base_np = forge._np
_MODIFIER_FORMS = {
    "en": {"OLD": lambda n, g: "old", "SMALL": lambda n, g: "small", "YOUNG": lambda n, g: "young"},
    "fr": {
        "PETIT": lambda n, g: ("petites" if n == "pl" else "petite") if g == "f" else ("petits" if n == "pl" else "petit"),
        "GRAND": lambda n, g: ("grandes" if n == "pl" else "grande") if g == "f" else ("grands" if n == "pl" else "grand"),
        "VIEUX": lambda n, g: ("vieilles" if n == "pl" else "vieille") if g == "f" else "vieux",
    },
}

def _np_x28(lang, num, shape, rng, determiner="DEFINITE"):
    if not shape.startswith("MODIFIED_"):
        return _base_np(lang, num, shape, rng, determiner)
    codes = shape.removeprefix("MODIFIED_").split("_")
    base, gender, kind = _base_np(lang, num, "BARE", rng, determiner)
    det, noun = base.split(" ", 1)
    modifiers = " ".join(_MODIFIER_FORMS[lang][code](num, gender) for code in codes)
    return f"{det} {modifiers} {noun}", gender, kind

forge._np = _np_x28

_PASSIVE_SHAPES = {
    "en": ("BARE", "MODIFIED_OLD", "MODIFIED_SMALL", "MODIFIED_YOUNG",
           "DOUBLE_OLD_SMALL", "DOUBLE_SMALL_OLD", "DOUBLE_OLD_YOUNG",
           "DOUBLE_YOUNG_OLD", "DOUBLE_SMALL_YOUNG", "DOUBLE_YOUNG_SMALL"),
    "fr": ("BARE", "MODIFIED_PETIT", "MODIFIED_GRAND", "MODIFIED_VIEILLE",
           "DOUBLE_PETIT_GRAND", "DOUBLE_GRAND_PETIT", "DOUBLE_PETIT_VIEILLE",
           "DOUBLE_VIEILLE_PETIT", "DOUBLE_GRAND_VIEILLE", "DOUBLE_VIEILLE_GRAND"),
}
# Add a genuinely longer prenominal structure when passive pairs exhaust the
# remaining signatures. The tree records all three modifier slots.
for language, codes in {"en": ("OLD", "SMALL", "YOUNG"),
                        "fr": ("PETIT", "GRAND", "VIEILLE")}.items():
    _PASSIVE_SHAPES[language] += tuple("TRIPLE_" + "_".join(items) for items in permutations(codes))

_PASSIVE_MODIFIERS = {
    "en": {"OLD": "old", "SMALL": "small", "YOUNG": "young"},
    "fr": {"PETIT": "petit", "GRAND": "grand", "VIEILLE": "vieux"},
}

def _passive_modifier(lang, shape, gender, number):
    if shape == "BARE":
        return ""
    parts = shape.split("_")[1:]
    result=[]
    for part in parts:
        base=_PASSIVE_MODIFIERS[lang][part]
        if lang == "fr":
            if part == "VIEILLE":
                form = "vieille" if gender == "f" else "vieux"
                if number == "pl" and gender == "f": form = "vieilles"
            else:
                form = base + ("e" if gender == "f" else "") + ("s" if number == "pl" else "")
        else:
            form=base
        result.append(form)
    return " ".join(result) + " "

_base_realize_clause = forge.realize_clause
def _realize_clause_x28(tree, clause, rng):
    if tree.get("voice") == "ACTIVE" and tree.get("complement") == "PREDICATIVE":
        return copular_clause(tree, clause, rng, _base_realize_clause)
    if tree.get("voice") != "PASSIVE":
        return _base_realize_clause(tree, clause, rng)
    lang=tree["lang"]; number=clause["subject"]["number"]
    agent_number = tree.get("agent_number", number)
    if lang == "en":
        pdet=("the" if tree.get("patient_determiner") != "DEMONSTRATIVE" else
              "this" if number == "sg" else "these")
        adet=("the" if tree.get("agent_determiner") != "DEMONSTRATIVE" else
              "this" if agent_number == "sg" else "these")
        patient=f"{pdet} {_passive_modifier(lang,tree['patient_shape'],'x',number)}{'letter' if number == 'sg' else 'letters'}"
        agent=f"{adet} {_passive_modifier(lang,tree['agent_shape'],'m',agent_number)}{'guard' if agent_number == 'sg' else 'guards'}"
        copula="was" if number == "sg" else "were"
        text=f"{patient} {copula} opened by {agent}"; head="opened"
    else:
        pdet=(('la' if number == 'sg' else 'les') if tree.get('patient_determiner') != 'DEMONSTRATIVE' else
              'cette' if number == 'sg' else 'ces')
        adet=(('le' if agent_number == 'sg' else 'les') if tree.get('agent_determiner') != 'DEMONSTRATIVE' else
              'ce' if agent_number == 'sg' else 'ces')
        patient=f"{pdet} {_passive_modifier(lang,tree['patient_shape'],'f',number)}{'lettre' if number == 'sg' else 'lettres'}"
        agent=f"{adet} {_passive_modifier(lang,tree['agent_shape'],'m',agent_number)}{'chien' if agent_number == 'sg' else 'chiens'}"
        vp=('a été ouverte' if number == 'sg' else 'ont été ouvertes')
        text=f"{patient} {vp} par {agent}"; head='ouverte' if number == 'sg' else 'ouvertes'
    ps=text.index(patient); hs=text.index(head); ag=text.rindex(agent)
    return text, {"subject_span":[ps,ps+len(patient)],"head_span":[hs,hs+len(head)],
        "subject_text":patient,"head_text":head,"lemma":"open" if lang == 'en' else 'ouvrir',
        "number":number,"voice":"PASSIVE","aspect":"PAST","complement":"NONE",
        "negated":False,"noun_kind":"NP","patient_span":[ps,ps+len(patient)],
        "agent_span":[ag,ag+len(agent)]}

forge.realize_clause = _realize_clause_x28


def integrity(text: str) -> str:
    if "\ufffd" in text or unicodedata.normalize("NFC", text) != text:
        raise ValueError("Unicode/NFC integrity failure")
    if "\u00c3" in text or "\u00c2" in text:
        raise ValueError("mojibake detected")
    if re.search(r"(?<=\w)\?(?=\w)", text):
        raise ValueError("replacement question mark inside token")
    if text.encode("utf-8").decode("utf-8") != text:
        raise ValueError("UTF-8 roundtrip failure")
    return text


def force_focus(tree: dict, family: str, rng: random.Random) -> dict:
    tree = json.loads(json.dumps(tree))
    tree["focus"] = family
    p = tree["clauses"][0]["predicate"]
    if family == "objects_recipients":
        tree["complement"] = p["complement"] = "OBJECT"
    elif family == "prepositions_complements":
        tree["complement"] = p["complement"] = "PP"
    elif family == "tense_aspect":
        tree["aspect"] = p["aspect"] = rng.choice(("PAST", "PROGRESSIVE", "PERFECT"))
    elif family == "negation_interrogation":
        if rng.randrange(2):
            tree["polarity"] = p["polarity"] = "NEGATIVE"
            tree["question"] = p["question"] = False
        else:
            tree["polarity"] = p["polarity"] = "POSITIVE"
            tree["question"] = p["question"] = True
    elif family == "active_passive":
        tree["voice"] = p["voice"] = "PASSIVE"
        tree["aspect"] = p["aspect"] = "PAST"
        tree["complement"] = p["complement"] = "NONE"
        tree["polarity"] = p["polarity"] = "POSITIVE"
        tree["question"] = p["question"] = False
        tree["patient_shape"] = rng.choice(_PASSIVE_SHAPES[tree["lang"]])
        tree["agent_shape"] = rng.choice(_PASSIVE_SHAPES[tree["lang"]])
        tree["agent_number"] = rng.choice(("sg", "pl"))
    elif family in {"noun_groups", "grammatical_ambiguity"}:
        # Keep the ambiguity focus while varying NP structure independently:
        # determiner, number, and a realized prenominal modifier are AST fields,
        # not lexical substitutions hidden from the tree signature.
        for clause in tree["clauses"]:
            subj = clause["subject"]
            adjective = rng.choice(("OLD", "SMALL", "YOUNG") if tree["lang"] == "en"
                                   else ("PETIT", "GRAND", "VIEUX"))
            subj["shape"] = f"MODIFIED_{adjective}"
            subj["modifier"] = f"PRENOMINAL_{adjective}"
            subj["determiner"] = rng.choice(("DEFINITE", "DEMONSTRATIVE"))
    elif family in {"conjugation", "agreement"}:
        tree["aspect"] = p["aspect"] = rng.choice(("SIMPLE", "PAST", "PROGRESSIVE", "PERFECT"))
    if tree["lang"] == "fr" and tree["aspect"] in {"PAST", "PERFECT"} and tree["polarity"] == "NEGATIVE":
        tree["polarity"] = p["polarity"] = "POSITIVE"
    for clause in tree["clauses"]:
        predicate = clause["predicate"]
        for key in ("aspect", "voice", "complement", "polarity", "question"):
            predicate[key] = tree[key]
    return tree


def make_single(family: str, lang: str, rng: random.Random, *, simple: bool = False) -> tuple[dict, str, dict]:
    tree = force_focus(forge.build_tree(family, lang, rng), family, rng)
    if tree.get("question"):
        tree["type"] = "SIMPLE"
        tree["clauses"] = tree["clauses"][:1]
    if tree.get("voice") != "PASSIVE":
        forms = tuple(_MODIFIER_FORMS[lang])
        shapes = ["BARE"] + ["MODIFIED_" + "_".join(parts)
                             for size in (1, 2, 3) for parts in permutations(forms, size)]
        for clause in tree["clauses"]:
            subject = clause["subject"]
            if subject["shape"] not in {"BARE", "MODIFIED"} and not subject["shape"].startswith("MODIFIED_"):
                continue
            shape = rng.choice(shapes[1:] if family == "noun_groups" else shapes)
            subject.update(shape=shape, modifier=shape.removeprefix("MODIFIED_") if shape != "BARE" else "NONE",
                           determiner=rng.choice(("DEFINITE", "DEMONSTRATIVE")))
    if simple:
        tree["type"] = "SIMPLE"
        tree["clauses"] = tree["clauses"][:1]
        tree["question"] = tree["clauses"][0]["predicate"]["question"] = False
    text, oracle = forge.compose(tree, rng)
    # X18 shifted relation/clause spans for coordinated trees but retained
    # feature spans in child-local coordinates. Rebase feature spans from
    # their independently realized subject anchor before X21 uses the oracle.
    fixed=[]
    for feature, clause_span in zip(oracle.get("features", []), oracle.get("clause_spans", [])):
        local_subject=feature.get("subject_span")
        global_subject=clause_span.get("subject_span")
        if not local_subject or not global_subject:
            raise ValueError("missing AST subject anchor in X18 output")
        offset=global_subject[0]-local_subject[0]
        fixed.append(_shift(feature,offset))
    oracle["features"]=fixed
    _bind_surface_text(text, oracle)
    return tree, integrity(text), oracle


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


def make_cross(depth: int, lang: str, rng: random.Random) -> tuple[dict, str, dict]:
    count = depth if depth < 4 else rng.choice((4, 5, 6))
    focuses = rng.sample(COMPOSABLE, depth)
    children = []
    chosen = list(focuses)
    while len(chosen) < count:
        chosen.append(rng.choice(focuses))
    for focus in chosen:
        child, text, oracle = make_single(focus, lang, rng, simple=True)
        children.append((child, text.rstrip(".!?"), oracle))
    topology = rng.choice(("COORD_CHAIN", "SUBORD_CHAIN"))
    pieces = []; joiners = []
    offsets = []
    cursor = 0
    if topology == "SUBORD_CHAIN":
        prefix = "When " if lang == "en" else "Quand "
        pieces.append(prefix); cursor += len(prefix)
    for i, (_, chunk, _) in enumerate(children):
        if i:
            separator = ", " if topology == "SUBORD_CHAIN" and i == 1 else (
                rng.choice((" and ", " but ")) if lang == "en" else rng.choice((" et ", " mais ")))
            joiners.append(separator); pieces.append(separator); cursor += len(separator)
        # The first clause follows the subordinator ("When"/"Quand"), so it
        # is not sentence-initial and must be lowercase too. Later clauses
        # after a comma/coordinator are likewise lowercase.
        surface = (chunk[0].lower() + chunk[1:]
                   if topology == "SUBORD_CHAIN" or i > 0 else chunk)
        offsets.append(cursor)
        pieces.append(surface); cursor += len(surface)
    text = "".join(pieces) + "."
    integrity(text)
    features=[]; relations=[]; roles=[]; clause_spans=[]
    for (child, _, oracle), off in zip(children, offsets):
        shifted = _shift(oracle, off)
        features.extend(shifted.get("features", []))
        relations.extend(shifted.get("relations", []))
        roles.extend(shifted.get("grammatical_roles", []))
        clause_spans.extend(shifted.get("clause_spans", []))
    tree = {
        "type": topology, "lang": lang, "composition_depth": depth,
        "clause_count": count, "focus_families": focuses,
        "connectors": joiners, "clauses": [c[0] for c in children],
        "active_mechanisms": sorted(set().union(*(mechanisms(c[0]) for c in children)) | {"clause_composition"}),
        "oracle_basis": "child ASTs plus deterministic realization and offset shifts; parser not consulted",
    }
    oracle = {
        "status": "SCORABLE", "relations": relations, "grammatical_roles": roles,
        "clause_spans": clause_spans, "features": features,
        "focus": "cross_composition", "mechanisms": tree["active_mechanisms"],
        "composition_depth": depth,
        "oracle_basis": "independent child ASTs and surface realization; no parser output",
        "complete_interaction_oracle": "HOLD: X18 relation schema only certifies clause subject/head pairs",
    }
    _bind_surface_text(text, oracle)
    return tree, integrity(text), oracle


def signature(tree: dict) -> str:
    return json.dumps(tree, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


