"""Canonical 50-Concept Hanzi Interlanguage Registry (V9 recovery).

Historical source:
  Eaubin08/obsidia-x108-proofs::_source_packs/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json

Boundary:
  - hanzi_is_source_of_truth = False (compact symbolic accelerator only)
  - decision_authority = KX108_ONLY, readonly = True, advisory_only = True
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

_KNOWN_CANONICAL_CODES: frozenset[str] = frozenset({
    "X108", "KX108", "P88", "P1", "P2", "P3", "P34", "P35", "P68",
    "F10", "F63", "F65", "B6", "B7", "E11",
    "C1", "C12", "C265", "C273", "C274", "C275", "C276", "C277", "C278",
    "OS0", "OS1", "OS2", "OS3", "OS4", "S1", "S2", "S3", "S4",
    "L2", "D1", "D2", "K0", "K1", "K2", "K3", "K4", "K5",
})


def classify_symbolic_identifiers(query: str, reference_text: str = "") -> dict[str, Any]:
    """Distinguish KNOWN_CANONICAL_SYMBOL from UNKNOWN_SYMBOL without inventing concepts."""
    tokens = re.findall(r"\b[A-Z]{1,4}\d{1,4}\b", query or "")
    known: list[str] = []
    unknown: list[str] = []
    ref_up = (reference_text or "").upper()
    for tok in tokens:
        if tok in _KNOWN_CANONICAL_CODES or (ref_up and tok in ref_up):
            if tok not in known:
                known.append(tok)
        else:
            if tok not in unknown:
                unknown.append(tok)
    return {
        "known_symbols": known,
        "unknown_symbols": unknown,
        "status": "UNKNOWN_SYMBOL" if unknown else ("KNOWN_CANONICAL_SYMBOL" if known else "NONE"),
    }

_CANON_PATH = Path(__file__).resolve().parent / "data" / "reverse_os_interlanguage_canon_v1.json"


def _fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()


@lru_cache(maxsize=1)
def load_hanzi_canon() -> dict[str, Any]:
    raw = _CANON_PATH.read_text(encoding="utf-8-sig")
    data = json.loads(raw)
    return data


def get_hanzi_canon_summary() -> dict[str, Any]:
    data = load_hanzi_canon()
    concepts = data.get("concepts") or []
    policy = data.get("language_policy") or {}
    return {
        "schema": data.get("schema"),
        "concepts_count": len(concepts),
        "hanzi_role": policy.get("hanzi_role", "compact symbolic accelerator"),
        "hanzi_is_source_of_truth": bool(policy.get("hanzi_is_source_of_truth", False)),
        "ir_alphabet": list(data.get("ir_alphabet") or []),
        "decision_authority": (data.get("authority") or {}).get("decision_authority", "KX108_ONLY"),
    }


def lookup_hanzi_concepts(text: str, *, max_matches: int = 6) -> list[dict[str, Any]]:
    """Match canonical Hanzi concepts from utterance/topic without inventing concepts."""
    data = load_hanzi_canon()
    concepts = data.get("concepts") or []
    folded = _fold(text)
    raw = text or ""
    matches: list[dict[str, Any]] = []
    for item in concepts:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id") or "")
        fr = str(item.get("fr") or "")
        en = str(item.get("en") or "")
        hz = str(item.get("hanzi") or "")
        if (
            (hz and hz in raw)
            or (cid and cid.replace("_", " ") in folded)
            or (fr and len(fr) >= 4 and _fold(fr) in folded)
            or (en and len(en) >= 4 and _fold(en) in folded)
        ):
            matches.append({
                "id": cid,
                "fr": fr,
                "en": en,
                "hanzi": hz,
                "math": item.get("math"),
                "geometry": item.get("geometry"),
                "ir_hint": list(item.get("ir_hint") or []),
                "hanzi_is_source_of_truth": False,
            })
            if len(matches) >= max_matches:
                break
    return matches


__all__ = [
    "load_hanzi_canon",
    "get_hanzi_canon_summary",
    "lookup_hanzi_concepts",
    "classify_symbolic_identifiers",
]
