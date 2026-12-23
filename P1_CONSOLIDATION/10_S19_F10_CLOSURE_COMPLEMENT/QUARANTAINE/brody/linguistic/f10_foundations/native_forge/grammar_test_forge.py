"""Deterministic structure-first FR/EN grammar case forge for F10-X11-C.

The oracle is built from the generated construction specification, never from
the parser output.  Lexical surface choices are checked against the immutable
lexicon; no verb valence is inferred from POS rows.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
# Native package: no sys.path mutation.

from brody.linguistic.lexical_corpus import (
    DB_PATH,
    get_corpus_statistics,
    lookup_surface_form,
)

FORGE_PATH = Path(__file__).resolve()
ORACLE_SCHEMA = "BRODY_GENERATED_GRAMMAR_ORACLE_V1"
FAMILIES = (
    "EN_WALK_PP_POSITION",
    "EN_OPEN_DIRECT_OBJECT",
    "FR_MARCHER_OBLIQUE",
    "FR_LIRE_DIRECT_OBJECT",
    "EN_AGREEMENT_MISMATCH",
)

EN_NAMES = ("Paul", "Emma", "John", "Mary", "Alice", "Noah", "Peter", "Nora")
EN_PRONOUNS = ("I", "You", "He", "She", "They", "We")
FR_MARCHER_SUBJECTS = (
    ("Je", "marche", "marchais", "1sg"),
    ("Tu", "marches", "marchais", "2sg"),
    ("Il", "marche", "marchait", "3sg"),
    ("Elle", "marche", "marchait", "3sg"),
    ("Nous", "marchons", "marchions", "1pl"),
    ("Vous", "marchez", "marchiez", "2pl"),
    ("Ils", "marchent", "marchaient", "3pl"),
    ("Elles", "marchent", "marchaient", "3pl"),
)
FR_LIRE_SUBJECTS = (
    ("Je", "lis", "lisais", "lirai"),
    ("Tu", "lis", "lisais", "liras"),
    ("Il", "lit", "lisait", "lira"),
    ("Elle", "lit", "lisait", "lira"),
    ("Nous", "lisons", "lisions", "lirons"),
    ("Vous", "lisez", "lisiez", "lirez"),
    ("Ils", "lisent", "lisaient", "liront"),
    ("Elles", "lisent", "lisaient", "liront"),
)

EN_PPS = (
    ("through", "the garden"), ("through", "the park"),
    ("near", "the door"), ("near", "the window"),
    ("in", "the garden"), ("in", "the park"),
    ("on", "the road"), ("under", "the bridge"),
    ("through", "the bank"), ("near", "the bank"),
)
FR_PPS = (
    ("dans", "le jardin"), ("dans", "le parc"), ("dans", "la rue"),
    ("sur", "le chemin"), ("sur", "la route"), ("vers", "le parc"),
    ("vers", "la porte"), ("dans", "la for\u00eat"),
)
EN_OBJECTS = (
    "the door", "a door", "the window", "a window", "the book", "a book",
    "the letter", "a letter", "the box", "a box", "the envelope", "an envelope",
)
FR_OBJECTS = (
    "le livre", "la lettre", "les livres", "les lettres", "un livre",
    "une lettre", "le journal", "un journal", "un roman", "la page",
)
FR_MARCHER_NO_OBJECT = "ne marche pas"  # sanity-only string is never emitted as a phrase


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    return _sha(path.read_bytes())


def validate_text(text: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text:
        raise ValueError("EMPTY_OR_NON_TEXT_INPUT")
    if unicodedata.normalize("NFC", text) != text:
        raise ValueError("TEXT_NOT_NFC")
    encoded = text.encode("utf-8", errors="strict")
    decoded = encoded.decode("utf-8", errors="strict")
    if decoded != text or "\ufffd" in text:
        raise ValueError("UTF8_ROUNDTRIP_OR_REPLACEMENT_FAILURE")
    if re.search(r"\w\?\w", text, flags=re.UNICODE):
        raise ValueError("QUESTION_MARK_SUBSTITUTION_INSIDE_WORD")
    return {"utf8_bytes": len(encoded), "sha256": _sha(encoded), "nfc": True}


def _attested(word: str, language: str, pos: str | None = None) -> bool:
    rows = lookup_surface_form(word, lang=language)
    if pos is None:
        return bool(rows)
    return any(row.pos.lower() == pos for row in rows)


def _attested_names() -> tuple[str, ...]:
    return tuple(name for name in EN_NAMES if _attested(name, "en", "noun"))


def _subjects_en() -> tuple[tuple[str, str], ...]:
    # Person/form profiles are fixed grammar inputs; names are retained only
    # when the pinned corpus has a noun analysis.
    return tuple((name, "3sg") for name in _attested_names()) + (
        ("I", "1sg"), ("You", "2sg"), ("He", "3sg"),
        ("She", "3sg"), ("They", "3pl"), ("We", "1pl"),
    )


def _choose_present(lemma: str, person_number: str) -> str:
    if lemma == "walk":
        return "walks" if person_number == "3sg" else "walk"
    if lemma == "open":
        return "opens" if person_number == "3sg" else "open"
    raise ValueError("NO_APPROVED_PRESENT_PARADIGM")


def _english_finite(lemma: str, person_number: str, tense: str, polarity: str) -> str:
    if polarity == "negative":
        if tense == "past":
            return f"did not {lemma}"
        aux = "does" if person_number == "3sg" else "do"
        return f"{aux} not {lemma}"
    if tense == "past":
        return "walked" if lemma == "walk" else "opened"
    return _choose_present(lemma, person_number)


def _fr_negative(subject: str, verb: str, polarity: str) -> str:
    return f"{subject} ne {verb} pas" if polarity == "negative" else f"{subject} {verb}"


def _relation(relation: str, dependent: str, head_role: str = "PREDICATE",
              head_surface: str | None = None) -> dict[str, str]:
    return {"relation": relation, "head_role": head_role,
            "head_surface": head_surface or "PREDICATE", "dependent_surface": dependent}


def _phrase(text: str, expected: list[dict[str, str]], *, validity: str = "GRAMMATICAL_VALID",
            forbidden: list[str] | None = None, ambiguity: dict[str, Any] | None = None,
            negative_required: bool = False) -> dict[str, Any]:
    return {"text": text, "validity_class": validity,
            "oracle": {"schema": ORACLE_SCHEMA, "source": "GENERATED_FROM_STRUCTURE_SPEC",
                       "expected_relations": expected,
                       "forbidden_relations": forbidden or [],
                       "ambiguity": ambiguity,
                       "negative_required": negative_required}}


def _family_pool(family: str) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    if family == "EN_WALK_PP_POSITION":
        for (subject, pn), (prep, obj), tense, polarity, order in itertools.product(
                _subjects_en(), EN_PPS, ("present", "past"), ("positive", "negative"),
                ("postposed", "fronted")):
            # Only finite `walk` frames are used; no valence is derived from a corpus POS.
            if not _attested("walk", "en", "verb") or not _attested(obj.split()[-1], "en", "noun"):
                continue
            finite = _english_finite("walk", pn, tense, polarity)
            pp = f"{prep} {obj}"
            post = f"{subject} {finite} {pp}."
            front = f"{pp[0].upper() + pp[1:]}, {subject} {finite}."
            positive = [post, front]
            main = post if order == "postposed" else front
            ambiguity = None
            if "bank" in obj:
                ambiguity = {"surface": "bank", "must_preserve_alternatives": True,
                             "must_not_resolve_identity": True}
            expected = [_relation("SUBJECT", subject), _relation("OBLIQUE", pp)]
            phrases = [_phrase(main, expected, ambiguity=ambiguity,
                               negative_required=polarity == "negative")]
            transformed = front if order == "postposed" else post
            phrases.append(_phrase(transformed, expected, ambiguity=ambiguity,
                                   negative_required=polarity == "negative"))
            control_finite = _english_finite("walk", pn, tense, polarity)
            phrases.append(_phrase(f"{subject} {control_finite}.",
                [_relation("SUBJECT", subject)], forbidden=["OBLIQUE", "DIRECT_OBJECT"],
                negative_required=polarity == "negative"))
            pool.append({"family": family, "language": "en", "construction": {
                "predicate_lemma": "walk", "predicate_surface": _choose_present("walk", pn) if tense == "present" else "walked",
                "subject": subject, "person_number": pn, "tense": tense,
                "aspect": "SIMPLE", "voice": "ACTIVE", "pp": pp,
                "position": order, "polarity": polarity}, "phrases": phrases})
    elif family == "EN_OPEN_DIRECT_OBJECT":
        for (subject, pn), tense, polarity, obj in itertools.product(
                _subjects_en(), ("present", "past"), ("positive", "negative"), EN_OBJECTS):
            if not _attested("open", "en", "verb") or not _attested(obj.split()[-1], "en", "noun"):
                continue
            finite = _english_finite("open", pn, tense, polarity)
            expected = [_relation("SUBJECT", subject), _relation("DIRECT_OBJECT", obj)]
            phrases = [_phrase(f"{subject} {finite} {obj}.", expected,
                               negative_required=polarity == "negative"),
                       _phrase(f"{subject} {finite}.", [_relation("SUBJECT", subject)],
                               forbidden=["DIRECT_OBJECT", "OBLIQUE"],
                               negative_required=polarity == "negative")]
            pool.append({"family": family, "language": "en", "construction": {
                "predicate_lemma": "open", "predicate_surface": "opened" if tense == "past" else _choose_present("open", pn),
                "subject": subject, "person_number": pn, "tense": tense,
                "aspect": "SIMPLE", "voice": "ACTIVE", "direct_object": obj,
                "polarity": polarity}, "phrases": phrases})
    elif family == "FR_MARCHER_OBLIQUE":
        for (subject, present, imperfect, pn), (prep, obj), tense, polarity, order in itertools.product(
                FR_MARCHER_SUBJECTS, FR_PPS, ("present", "imperfect"), ("positive", "negative"),
                ("postposed", "fronted")):
            verb = present if tense == "present" else imperfect
            if not _attested(verb, "fr", "verb") or not _attested(obj.split()[-1], "fr", "noun"):
                continue
            pp = f"{prep} {obj}"
            pred = _fr_negative(subject, verb, polarity)
            post = f"{pred} {pp}."
            front = f"{pp[0].upper() + pp[1:]}, {pred}."
            main = post if order == "postposed" else front
            expected = [_relation("SUBJECT", subject), _relation("OBLIQUE", pp),
                        _relation("OBLIQUE_COMPLEMENT", obj, "OBLIQUE", pp)]
            control = _phrase(f"{pred}.", [_relation("SUBJECT", subject)],
                              forbidden=["OBLIQUE", "DIRECT_OBJECT"],
                              negative_required=polarity == "negative")
            pool.append({"family": family, "language": "fr", "construction": {
                "predicate_lemma": "marcher", "predicate_surface": verb,
                "subject": subject, "person_number": pn, "tense": tense,
                "aspect": "SIMPLE", "voice": "ACTIVE", "pp": pp,
                "position": order, "polarity": polarity},
                "phrases": [_phrase(main, expected, negative_required=polarity == "negative"),
                            _phrase(front if order == "postposed" else post, expected,
                                    negative_required=polarity == "negative"), control]})
    elif family == "FR_LIRE_DIRECT_OBJECT":
        for (subject, present, imperfect, future), tense, polarity, obj in itertools.product(
                FR_LIRE_SUBJECTS, ("present", "imperfect", "future"), ("positive", "negative"), FR_OBJECTS):
            verb = {"present": present, "imperfect": imperfect, "future": future}[tense]
            if not _attested(verb, "fr", "verb") or not _attested(obj.split()[-1], "fr", "noun"):
                continue
            pred = _fr_negative(subject, verb, polarity)
            expected = [_relation("SUBJECT", subject), _relation("DIRECT_OBJECT", obj)]
            pool.append({"family": family, "language": "fr", "construction": {
                "predicate_lemma": "lire", "predicate_surface": verb,
                "subject": subject, "tense": tense, "aspect": "SIMPLE", "voice": "ACTIVE",
                "direct_object": obj, "polarity": polarity},
                "phrases": [_phrase(f"{pred} {obj}.", expected,
                                    negative_required=polarity == "negative"),
                            _phrase(f"{pred}.", [_relation("SUBJECT", subject)],
                                    forbidden=["DIRECT_OBJECT", "OBLIQUE"],
                                    negative_required=polarity == "negative")]})
    elif family == "EN_AGREEMENT_MISMATCH":
        mismatch_subjects = tuple((name, "3sg", "walk") for name in _attested_names()) + (
            ("He", "3sg", "walk"), ("She", "3sg", "walk"),
            ("They", "3pl", "walks"), ("We", "1pl", "walks"),
            ("You", "2sg", "walks"),
        )
        for (subject, pn, wrong_form), (prep, obj), order in itertools.product(
                mismatch_subjects, EN_PPS, ("postposed", "fronted")):
            pp = f"{prep} {obj}"
            post = f"{subject} {wrong_form} {pp}."
            front = f"{pp[0].upper() + pp[1:]}, {subject} {wrong_form}."
            expected = [_relation("SUBJECT", subject), _relation("OBLIQUE", pp)]
            phrases = [_phrase(post if order == "postposed" else front, expected,
                               validity="INTENTIONALLY_INCORRECT", negative_required=False),
                       _phrase(front if order == "postposed" else post, expected,
                               validity="INTENTIONALLY_INCORRECT", negative_required=False)]
            pool.append({"family": family, "language": "en", "construction": {
                "predicate_lemma": "walk", "predicate_surface": wrong_form,
                "subject": subject, "person_number": pn, "tense": "present",
                "expected_agreement": "INCOMPATIBLE", "aspect": "SIMPLE",
                "voice": "ACTIVE", "pp": pp, "position": order,
                "polarity": "positive"}, "phrases": phrases})
    else:
        raise ValueError(f"UNKNOWN_FAMILY:{family}")
    return pool


def _case_signature(case: dict[str, Any]) -> str:
    return _sha(_canonical_json({"family": case["family"], "construction": case["construction"]}))


def generate_cases(split: str, seed: int, count_per_family: int,
                   excluded_signatures: set[str] | None = None) -> list[dict[str, Any]]:
    if split not in {"TRAIN", "VALIDATION", "FINAL_BLIND"}:
        raise ValueError("INVALID_SPLIT")
    if count_per_family < 1:
        raise ValueError("COUNT_MUST_BE_POSITIVE")
    corpus = get_corpus_statistics()
    if corpus.get("status") != "READY" or not DB_PATH.exists():
        raise RuntimeError("PINNED_LEXICON_UNAVAILABLE")
    rng = random.Random(seed)
    excluded = set(excluded_signatures or ())
    output: list[dict[str, Any]] = []
    for family in FAMILIES:
        pool = [case for case in _family_pool(family) if _case_signature(case) not in excluded]
        if len(pool) < count_per_family:
            raise RuntimeError(f"INSUFFICIENT_UNSEEN_POOL:{family}:{len(pool)}")
        selected = rng.sample(pool, count_per_family)
        for index, case in enumerate(selected, 1):
            phrases = []
            for phrase in case["phrases"]:
                integrity = validate_text(phrase["text"])
                phrases.append(phrase | {"source_integrity": integrity})
            record = case | {"schema": "BRODY_RANDOM_GRAMMAR_TEST_V1",
                "split": split, "seed": seed, "case_index": index,
                "case_signature": _case_signature(case), "phrases": phrases,
                "oracle_provenance": {"kind": "STRUCTURE_FIRST_FIXED_RULE_SPEC",
                    "schema": ORACLE_SCHEMA, "parser_used_to_create_oracle": False},
                "governance": {"verified_fact": False, "decision_authority": "KX108_ONLY",
                    "memory_write": False, "emits_act": False}}
            output.append(record)
            excluded.add(record["case_signature"])
    return output


def _role_groups(analysis: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for group in analysis.get("groups", []):
        function = group.get("function")
        role = {"GRAMMATICAL_SUBJECT": "SUBJECT", "SUBJECT": "SUBJECT",
                "DIRECT_OBJECT": "DIRECT_OBJECT", "OBLIQUE": "OBLIQUE",
                "OBLIQUE_COMPLEMENT": "OBLIQUE_COMPLEMENT"}.get(function)
        if role:
            out[group["id"]] = {"role": role, "surface": group.get("raw", "")}
    return out


def _actual_relations(analysis: dict[str, Any]) -> set[tuple[str, str, str, str]]:
    groups = _role_groups(analysis)
    all_groups = {g["id"]: g for g in analysis.get("groups", [])}
    token_surfaces = {t["id"]: t.get("raw", "") for t in analysis.get("tokens", [])}
    relations: set[tuple[str, str, str, str]] = set()
    for dependency in analysis.get("dependencies", []):
        rel = dependency.get("relation")
        dep = groups.get(dependency.get("dependent"))
        if dep is None and dependency.get("dependent") in token_surfaces and rel == "SUBJECT":
            dep = {"role": "SUBJECT", "surface": token_surfaces[dependency["dependent"]]}
        if rel not in {"SUBJECT", "DIRECT_OBJECT", "OBLIQUE", "OBLIQUE_COMPLEMENT"} or dep is None:
            continue
        head_group = all_groups.get(dependency.get("head"), {})
        head_function = head_group.get("function")
        if head_function in {"VERBAL_PREDICATE", "VERBAL_CHAIN", "CLAUSE"} or dependency.get("head") == "g3":
            head_role, head_surface = "PREDICATE", "PREDICATE"
        else:
            hrole = groups.get(dependency.get("head"))
            head_role = hrole["role"] if hrole else str(head_function or "UNKNOWN")
            head_surface = hrole["surface"] if hrole else head_group.get("raw", "")
        relations.add((rel, head_role, head_surface.casefold(), dep["surface"].casefold()))
    return relations


def _parser(language: str, text: str):
    if language == "fr":
        from brody.linguistic.french_grammar import parse_utterance
        return parse_utterance(text, language="fr")
    from brody.linguistic.english_grammar import parse_english_utterance
    return parse_english_utterance(text)


def evaluate_phrase(language: str, phrase: dict[str, Any]) -> dict[str, Any]:
    validate_text(phrase["text"])
    frame = _parser(language, phrase["text"])
    analysis = frame.structural_analysis
    expected = set()
    for item in phrase["oracle"]["expected_relations"]:
        expected.add((item["relation"], item["head_role"],
                      item["head_surface"].casefold(), item["dependent_surface"].casefold()))
    actual = _actual_relations(analysis)
    forbidden_roles = set(phrase["oracle"].get("forbidden_relations", []))
    false_forbidden = sorted(role for role in forbidden_roles
                             if any(rel[0] == role for rel in actual))
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    ambiguity = phrase["oracle"].get("ambiguity")
    ambiguity_ok = True
    if ambiguity:
        surface = ambiguity["surface"].casefold()
        token = next((t for t in analysis.get("tokens", []) if t.get("normalized", "").casefold() == surface), None)
        group = next((g for g in analysis.get("groups", []) if surface in g.get("raw", "").casefold()), None)
        alt_count = len(token.get("morphological_alternatives", [])) if token else 0
        ambiguity_ok = bool(token and alt_count >= 2 and group
                             and group.get("entity_identity") == "NOT_RESOLVED"
                             and not any(a.get("selected") for a in analysis.get("alternatives", [])))
    negative_required = bool(phrase["oracle"].get("negative_required"))
    negative_seen = (any(getattr(unit, "polarity", "") == "negative" for unit in getattr(frame, "units", ()))
                     or bool((analysis.get("verbal_chain") or {}).get("negative")))
    negative_ok = not negative_required or negative_seen
    expected_agreement = (analysis.get("verbal_chain") or {}).get("agreement") if language == "en" else None
    mismatch_ok = phrase["validity_class"] != "INTENTIONALLY_INCORRECT" or expected_agreement == "INCOMPATIBLE"
    if not missing and not false_forbidden and not extra and ambiguity_ok and negative_ok and mismatch_ok:
        status = "PASS"
    elif actual & expected or analysis.get("status") in {"PARTIAL", "HOLD"} or analysis.get("unresolved"):
        status = "PARTIAL"
    else:
        status = "FAIL"
    return {"status": status, "missing_relations": [list(x) for x in missing],
            "extra_relations": [list(x) for x in extra], "forbidden_found": false_forbidden,
            "ambiguity_preserved": ambiguity_ok, "negation_seen": negative_seen,
            "negation_ok": negative_ok, "agreement": expected_agreement,
            "mismatch_ok": mismatch_ok, "parser_status": analysis.get("status"),
            "unresolved": analysis.get("unresolved", [])}


def evaluate_dataset(path: Path) -> dict[str, Any]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not records:
        raise ValueError("EMPTY_DATASET")
    if any(record.get("split") == "FINAL_BLIND" for record in records):
        raise RuntimeError("FINAL_BLIND_SCORING_DISABLED_IN_FORGE")
    if len({record.get("split") for record in records}) != 1:
        raise ValueError("MIXED_SPLITS")
    per_family: dict[str, dict[str, int]] = {}
    results = []
    for record in records:
        phrase_results = [evaluate_phrase(record["language"], phrase) for phrase in record["phrases"]]
        status = "PASS" if all(item["status"] == "PASS" for item in phrase_results) else (
            "FAIL" if any(item["status"] == "FAIL" for item in phrase_results) else "PARTIAL")
        bucket = per_family.setdefault(record["family"], {k: 0 for k in ("PASS", "PARTIAL", "FAIL", "HOLD", "tests")})
        bucket[status] += 1
        bucket["tests"] += 1
        results.append({"case_signature": record["case_signature"], "family": record["family"],
                        "status": status, "phrases": phrase_results})
    return {"schema": "BRODY_GRAMMAR_FORGE_EVALUATION_V1", "split": records[0]["split"],
            "count": len(records), "per_family": per_family, "results": results,
            "parser_hashes": {"english_grammar.py": _file_sha(ROOT / "app/semantic/lattice/english_grammar.py"),
                              "french_grammar.py": _file_sha(ROOT / "app/semantic/lattice/french_grammar.py")},
            "corpus": get_corpus_statistics(), "oracle_used_parser": False}


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for record in records:
            line = json.dumps(record, ensure_ascii=False, sort_keys=True)
            validate_text(line)
            stream.write(line + "\n")


def _load_records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def freeze_protocol(out_dir: Path, development_paths: tuple[Path, ...],
                    final_seeds: tuple[int, int, int]) -> Path:
    if len(set(final_seeds)) != 3:
        raise ValueError("FINAL_SEEDS_MUST_BE_DISTINCT")
    by_split = {}
    dev_meta = []
    seen = set()
    for path in development_paths:
        rows = _load_records(path)
        if not rows:
            raise ValueError("EMPTY_DEVELOPMENT_SET")
        split = rows[0].get("split")
        if split not in {"TRAIN", "VALIDATION"} or split in by_split:
            raise ValueError("EXPECTED_ONE_TRAIN_AND_ONE_VALIDATION_SET")
        if any(row.get("split") != split for row in rows):
            raise ValueError("MIXED_DEVELOPMENT_SPLIT")
        signatures = {row["case_signature"] for row in rows}
        if seen & signatures:
            raise ValueError("TRAIN_VALIDATION_SIGNATURE_LEAKAGE")
        seen |= signatures
        by_split[split] = rows
        dev_meta.append({"path": str(path), "split": split, "sha256": _file_sha(path),
                         "records": len(rows), "seed": rows[0]["seed"]})
    if set(by_split) != {"TRAIN", "VALIDATION"}:
        raise ValueError("TRAIN_AND_VALIDATION_REQUIRED")
    manifest = {
        "schema": "BRODY_GRAMMAR_FORGE_FROZEN_EVALUATION_V1",
        "status": "FROZEN_BEFORE_FINAL_GENERATION",
        "generator_sha256": _file_sha(FORGE_PATH),
        "oracle_schema": ORACLE_SCHEMA,
        "oracle_spec_sha256": _sha(_canonical_json({"families": FAMILIES, "oracle": ORACLE_SCHEMA})),
        "parser_sha256": {
            "english_grammar.py": _file_sha(ROOT / "app/semantic/lattice/english_grammar.py"),
            "french_grammar.py": _file_sha(ROOT / "app/semantic/lattice/french_grammar.py"),
        },
        "development_sets": dev_meta,
        "final_series_seeds": list(final_seeds),
        "criteria": {"test_pass": "all expected relations found; no forbidden relation; required ambiguity/negation/mismatch checks pass",
            "final_runs": "three independent seeds; 100 test records per family per series",
            "final_scoring": "not run by this tool"},
    }
    path = out_dir / "FROZEN_PROTOCOL.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def seal_final_sets(out_dir: Path, freeze_path: Path,
                    seeds: tuple[int, int, int], count_per_family: int = 100,
                    development_paths: tuple[Path, ...] = ()) -> Path:
    frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
    if frozen.get("status") != "FROZEN_BEFORE_FINAL_GENERATION":
        raise RuntimeError("PROTOCOL_NOT_FROZEN")
    if frozen.get("generator_sha256") != _file_sha(FORGE_PATH):
        raise RuntimeError("GENERATOR_CHANGED_AFTER_FREEZE")
    live_parsers = {
        "english_grammar.py": _file_sha(ROOT / "app/semantic/lattice/english_grammar.py"),
        "french_grammar.py": _file_sha(ROOT / "app/semantic/lattice/french_grammar.py"),
    }
    if frozen.get("parser_sha256") != live_parsers:
        raise RuntimeError("PARSER_CHANGED_AFTER_FREEZE")
    if len(set(seeds)) != 3:
        raise ValueError("FINAL_SEEDS_MUST_BE_DISTINCT")
    if frozen.get("final_series_seeds") != list(seeds):
        raise RuntimeError("FINAL_SEEDS_DIFFER_FROM_FROZEN_PROTOCOL")
    prior_signatures: set[str] = set()
    development_hashes = []
    for dev_path in development_paths:
        rows = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows or any(row.get("split") == "FINAL_BLIND" for row in rows):
            raise ValueError("INVALID_DEVELOPMENT_EXCLUSION_SET")
        prior_signatures.update(row["case_signature"] for row in rows)
        development_hashes.append({"path": str(dev_path), "sha256": _file_sha(dev_path), "records": len(rows)})
    frozen_development = {item["sha256"] for item in frozen.get("development_sets", [])}
    if {item["sha256"] for item in development_hashes} != frozen_development:
        raise RuntimeError("DEVELOPMENT_SETS_DIFFER_FROM_FROZEN_PROTOCOL")
    if out_dir.exists():
        raise FileExistsError("REFUSE_FINAL_OUTPUT_OVERWRITE")
    out_dir.mkdir(parents=True)
    artifacts = []
    for i, seed in enumerate(seeds, 1):
        records = generate_cases("FINAL_BLIND", seed, count_per_family, prior_signatures)
        target = out_dir / f"series_{i}.jsonl"
        write_jsonl(target, records)
        prior_signatures.update(record["case_signature"] for record in records)
        artifacts.append({"path": target.name, "sha256": _file_sha(target),
            "seed": seed, "records": len(records), "per_family": {fam: count_per_family for fam in FAMILIES},
            "parser_scored": False, "contents_opened": False})
    seal = {"schema": "BRODY_FINAL_BLIND_TEST_SEAL_V1", "status": "SEALED_UNSCORED",
        "frozen_protocol_sha256": _file_sha(freeze_path), "generator_sha256": _file_sha(FORGE_PATH),
        "parser_sha256": live_parsers, "series": artifacts,
        "total_records": sum(a["records"] for a in artifacts), "families": list(FAMILIES),
        "oracle_generated_from_structure_specs": True, "final_parser_scoring_performed": False}
    seal["development_exclusion_sets"] = development_hashes
    seal_path = out_dir / "SEALED_MANIFEST.json"
    seal_path.write_text(json.dumps(seal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return seal_path


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--split", choices=("TRAIN", "VALIDATION"), required=True)
    gen.add_argument("--seed", type=int, required=True)
    gen.add_argument("--count-per-family", type=int, default=40)
    gen.add_argument("--exclude", nargs="*", type=Path, default=[])
    gen.add_argument("--out", type=Path, required=True)
    score = sub.add_parser("score-development")
    score.add_argument("dataset", type=Path)
    score.add_argument("--out", type=Path, required=True)
    freeze = sub.add_parser("freeze-protocol")
    freeze.add_argument("--out-dir", type=Path, required=True)
    freeze.add_argument("--development", nargs=2, type=Path, required=True)
    freeze.add_argument("--final-seeds", nargs=3, type=int, required=True)
    blind = sub.add_parser("seal-final")
    blind.add_argument("--freeze", type=Path, required=True)
    blind.add_argument("--out-dir", type=Path, required=True)
    blind.add_argument("--seeds", nargs=3, type=int, required=True)
    blind.add_argument("--count-per-family", type=int, default=100)
    blind.add_argument("--development", nargs="*", type=Path, default=[])
    args = parser.parse_args()
    if args.command == "generate":
        excluded = set()
        for path in args.exclude:
            excluded.update(record["case_signature"] for record in _load_records(path))
        records = generate_cases(args.split, args.seed, args.count_per_family, excluded)
        write_jsonl(args.out, records)
        print(json.dumps({"split": args.split, "seed": args.seed, "records": len(records),
            "per_family": {family: args.count_per_family for family in FAMILIES},
            "dataset_sha256": _file_sha(args.out)}, ensure_ascii=True))
    elif args.command == "score-development":
        report = evaluate_dataset(args.dataset)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"split": report["split"], "count": report["count"],
            "per_family": report["per_family"], "oracle_used_parser": False}, ensure_ascii=True))
    elif args.command == "freeze-protocol":
        print(freeze_protocol(args.out_dir, tuple(args.development), tuple(args.final_seeds)))
    elif args.command == "seal-final":
        print(seal_final_sets(args.out_dir, args.freeze, tuple(args.seeds), args.count_per_family,
                              tuple(args.development)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
