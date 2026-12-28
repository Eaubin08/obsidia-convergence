"""X24 independent AST-first combinatorial exam derived from X21 forge contracts.

It emits new training/validation ASTs and deeper clause compositions. The
oracle is generated from the source AST and realization metadata before any
parser invocation. Unsupported family contracts stay HOLD.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "evals"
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
SEEDS = {"x24": (924101, 924102, 924103)}

from . import _x24_x18_basis as forge

# X18's source has a mojibake literal for this one French paradigm cell.
# Repair only the isolated generator's in-memory table from the established
# orthographic form; X18 files and corpus remain untouched.
forge.VERBS["fr"]["marcher"]["sg"] = ("marche", "a march\u00e9", "est en train de marcher", "a march\u00e9")
forge.VERBS["fr"]["marcher"]["pl"] = ("marchent", "ont march\u00e9", "sont en train de marcher", "ont march\u00e9")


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
    elif family == "noun_groups":
        for clause in tree["clauses"]:
            subj = clause["subject"]
            subj["shape"] = "MODIFIED"
            subj["modifier"] = "PRENOMINAL"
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


def save_split(split: str) -> None:
    out=OUT/split; out.mkdir(parents=True,exist_ok=True)
    seen=set(); manifest={"schema":"F10_X24_COMBINATORIAL_AST_V1","split":split,
        "families":FAMILIES,"languages":["fr","en"],"series_seeds":list(SEEDS[split]),
        "individual_per_family_language_series":100,"cross_per_depth_language_series":100,
        "cross_depths":[2,3,4],"cross_depth4_clause_count":"4-6",
        "focus_families":COMPOSABLE,"oracle_contract":"subject_predicate relations only; mechanism-specific and full interaction contracts marked HOLD unless separately annotated",
        "oracle_provenance":"AST + deterministic realization before parser invocation",
        "unicode":"UTF-8, NFC, round-trip, U+FFFD/mojibake/replacement-question-mark rejection",
        "unsupported_family_contracts":sorted(HOLD)}
    prior_splits = ("train", "validation") if split == "x24" else ()
    prior_root = ROOT / "evals" / "x21"
    for prior in prior_splits:
        for path in (prior_root/prior).glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                old=json.loads(line)
                seen.add((old["family"],old["language"],signature(old["tree"])))
    counts={}; depth_counts={}
    for series,seed in enumerate(SEEDS[split],1):
        for lang in ("fr","en"):
            for family in FAMILIES:
                rng=random.Random(seed+sum(map(ord,family+lang)))
                rows=[]; local=set(); attempts=0
                while len(rows)<100 and attempts<50000:
                    attempts+=1
                    tree,text,oracle=make_single(family,lang,rng)
                    sig=signature(tree)
                    key=(family,lang,sig)
                    if key in seen or sig in local: continue
                    local.add(sig); seen.add(key)
                    row={"id":f"X24-{split}-{series}-{lang}-{family}-{len(rows)+1:03d}",
                         "family":family,"language":lang,"series":series,"seed":seed,
                         "tree":tree,"tree_signature_sha256":hashlib.sha256(sig.encode()).hexdigest(),
                         "text":text,"oracle":oracle,"family_status":"HOLD" if family in HOLD else "SCORABLE",
                         "x21_coverage":"SURFACE_GENERATED_DIAGNOSTIC" if family in HOLD else "AST_ORACLE_SUBJECT_PREDICATE"}
                    forge.validate_record(row)
                    rows.append(row)
                if len(rows)!=100: raise RuntimeError(f"unique AST exhaustion {split}/{series}/{lang}/{family}: {len(rows)}")
                (out/f"series{series}_{lang}_{family}.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows),encoding="utf-8",newline="\n")
                counts[f"{family}|{lang}|S{series}"]=len(rows)
            for depth in (2,3,4):
                rng=random.Random(seed+depth*100000+sum(map(ord,lang)))
                rows=[]; local=set(); attempts=0
                while len(rows)<100 and attempts<100000:
                    attempts+=1
                    tree,text,oracle=make_cross(depth,lang,rng)
                    sig=signature(tree)
                    key=(f"cross_depth_{depth}",lang,sig)
                    if key in seen or sig in local: continue
                    local.add(sig); seen.add(key)
                    fam=f"cross_depth_{depth}"
                    row={"id":f"X24-{split}-cross{depth}-{series}-{lang}-{len(rows)+1:03d}",
                         "family":fam,"language":lang,"series":series,"seed":seed+depth*100000,
                         "tree":tree,"tree_signature_sha256":hashlib.sha256(sig.encode()).hexdigest(),
                         "text":text,"oracle":oracle,"family_status":"SCORABLE",
                         "composition_depth":depth,"mechanisms":tree["active_mechanisms"]}
                    forge.validate_record(row)
                    rows.append(row)
                if len(rows)!=100: raise RuntimeError(f"cross AST exhaustion {split}/{series}/{lang}/depth{depth}")
                (out/f"cross_depth{depth}_series{series}_{lang}.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows),encoding="utf-8",newline="\n")
                depth_counts[f"depth{depth}|{lang}|S{series}"]=len(rows)
    manifest["individual_cases"]=sum(counts.values())
    manifest["cross_cases"]=sum(depth_counts.values())
    manifest["total_cases"]=manifest["individual_cases"]+manifest["cross_cases"]
    manifest["individual_cells"]=counts; manifest["cross_cells"]=depth_counts
    files=sorted(out.glob("*.jsonl")); h=hashlib.sha256()
    for f in files: h.update(f.name.encode()+b"\0"+hashlib.sha256(f.read_bytes()).digest())
    manifest["jsonl_bundle_sha256"]=h.hexdigest()
    (out/"GENERATION_MANIFEST.json").write_text(json.dumps(manifest,ensure_ascii=True,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps({"split":split,"individual_cases":manifest["individual_cases"],"cross_cases":manifest["cross_cases"],"total":manifest["total_cases"],"bundle":h.hexdigest(),"cross_depth_cells":depth_counts}))


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("split",choices=tuple(SEEDS)); args=ap.parse_args(); save_split(args.split)


if __name__=="__main__":main()
