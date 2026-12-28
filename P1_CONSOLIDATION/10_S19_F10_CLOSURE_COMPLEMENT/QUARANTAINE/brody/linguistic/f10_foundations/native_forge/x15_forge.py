"""Deterministic, independent X15 subject/predicate span evaluation sets."""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evals" / "sets"

EN_SUBJECTS = [
    ("the hound", "sg"), ("the guard", "sg"), ("Emma", "sg"),
    ("Paul", "sg"), ("the carpenters", "pl"), ("the bookbinders", "pl"),
    ("the children", "pl"), ("the guards", "pl"),
]
EN_PREDICATES = [
    "must walk", "can wait", "will run", "should bark",
    "must not wait", "will not walk", "might run", "can bark",
]
FR_SUBJECTS = [
    ("Paul", "sg"), ("Alice", "sg"), ("le chien", "sg"),
    ("le jardinier", "sg"), ("les chiens", "pl"), ("les enfants", "pl"),
    ("les gardes", "pl"), ("les jardiniers", "pl"),
]
FR_VERBS = {
    "sg": [("marcher", "marche"), ("courir", "court"),
           ("arriver", "arrive"), ("rester", "reste")],
    "pl": [("marcher", "marchent"), ("courir", "courent"),
           ("arriver", "arrivent"), ("rester", "restent")],
}


def nfc(text: str) -> str:
    if "\ufffd" in text:
        raise ValueError("replacement character in generated source")
    normalized = unicodedata.normalize("NFC", text)
    if normalized.encode("utf-8").decode("utf-8") != normalized:
        raise ValueError("UTF-8 round-trip failed")
    return normalized


def span(text: str, surface: str, start: int = 0) -> list[int]:
    a = text.index(surface, start)
    return [a, a + len(surface)]


def english_case(family, s1, p1, s2, p2):
    if family == "EN_COORDINATION":
        text = f"{s1} {p1} and {s2} {p2}."
        a = span(text, s1)
        b = span(text, s2, a[1])
        v1 = p1.split()[-1]
        v2 = p2.split()[-1]
        return text, [[a, span(text, v1, a[1])], [b, span(text, v2, b[1])]]
    left = f"When {s1} {p1},"
    text = f"{left} {s2} {p2}."
    a = span(text, s1)
    b = span(text, s2, len(left))
    v1 = p1.split()[-1]
    v2 = p2.split()[-1]
    return text, [[a, span(text, v1, a[1])], [b, span(text, v2, b[1])]]


def french_case(family, s1, v1, s2, v2):
    if family == "FR_COORDINATION":
        text = f"{s1} {v1} et {s2} {v2}."
    else:
        text = f"Quand {s1} {v1}, {s2} {v2}."
    a = span(text, s1)
    b = span(text, s2, a[1])
    return text, [[a, span(text, v1, a[1])], [b, span(text, v2, b[1])]]


def all_pairs(family):
    if family.startswith("EN_"):
        return list(itertools.product(EN_SUBJECTS, EN_PREDICATES,
                                      EN_SUBJECTS, EN_PREDICATES))
    return list(itertools.product(FR_SUBJECTS, FR_SUBJECTS,
                                  range(4), range(4)))


def build_case(family, row):
    if family.startswith("EN_"):
        (s1, _), p1, (s2, _), p2 = row
        text, expected = english_case(family, s1, p1, s2, p2)
    else:
        (s1, n1), (s2, n2), i1, i2 = row
        v1, v2 = FR_VERBS[n1][i1][1], FR_VERBS[n2][i2][1]
        text, expected = french_case(family, s1, v1, s2, v2)
    text = nfc(text)
    return {"text": text, "expected": expected}


def generate_development():
    OUT.mkdir(parents=True, exist_ok=True)
    for family in ("EN_COORDINATION", "EN_FRONTED_SUBORDINATION",
                   "FR_COORDINATION", "FR_FRONTED_SUBORDINATION"):
        pairs = all_pairs(family)
        rng = random.Random("X15-TRAIN-VALIDATION-" + family)
        rng.shuffle(pairs)
        for split, seed, start in (("TRAIN", 15101, 0), ("VALIDATION", 15102, 100)):
            chosen = pairs[start:start + 100]
            records = [build_case(family, row) for row in chosen]
            filename = f"{split}_{family}.json"
            write_dataset(OUT / filename, family, split, seed, records)


def generate_final():
    OUT.mkdir(parents=True, exist_ok=True)
    families = ("EN_COORDINATION", "EN_FRONTED_SUBORDINATION",
                "FR_COORDINATION", "FR_FRONTED_SUBORDINATION")
    for family in families:
        pairs = all_pairs(family)
        rng = random.Random("X15-TRAIN-VALIDATION-" + family)
        rng.shuffle(pairs)
        available = pairs[200:]
        for series_index, seed in enumerate((15103, 15104, 15105)):
            series_rng = random.Random(seed + sum(map(ord, family)))
            series_rng.shuffle(available)
            selected, available = available[:100], available[100:]
            records = [build_case(family, row) for row in selected]
            write_dataset(OUT / f"FINAL_{family}_S{series_index + 1}.json",
                          family, "FINAL", seed, records)


def write_dataset(path, family, split, seed, records):
    payload = {"schema": "BRODY_F10_X15_EVAL_V1", "family": family,
               "split": split, "seed": seed, "records": records}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    print(path.name, len(records), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "final":
        generate_final()
    else:
        generate_development()
