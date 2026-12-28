"""Fail-closed Unicode checks for the F10-X5 forge."""
from __future__ import annotations

import re
import unicodedata


class UnicodeIntegrityError(ValueError):
    pass


_WORD_SUBSTITUTION = re.compile(r"[\w]\?+[\w]", re.UNICODE)
_TRAILING_QUESTION = re.compile(r"\?+[\"'\u2019\u201d\)\]]*\s*$")


def normalize_and_verify(text: str) -> str:
    if not isinstance(text, str) or not text:
        raise UnicodeIntegrityError("TEXT_EMPTY_OR_NOT_STR")
    normalized = unicodedata.normalize("NFC", text)
    try:
        round_trip = normalized.encode("utf-8", errors="strict").decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise UnicodeIntegrityError("UTF8_ROUNDTRIP_FAILED") from exc
    if round_trip != normalized:
        raise UnicodeIntegrityError("UTF8_ROUNDTRIP_CHANGED_TEXT")
    if "\ufffd" in normalized:
        raise UnicodeIntegrityError("REPLACEMENT_CHARACTER_PRESENT")
    if any(unicodedata.category(ch) in {"Cs", "Cc"} and ch not in "\t\n\r" for ch in normalized):
        raise UnicodeIntegrityError("NON_TEXT_CONTROL_OR_SURROGATE")
    if _WORD_SUBSTITUTION.search(normalized):
        raise UnicodeIntegrityError("QUESTION_MARK_SUBSTITUTION_INSIDE_WORD")
    for i, ch in enumerate(normalized):
        if ch == "?" and not _TRAILING_QUESTION.search(normalized[i:]):
            raise UnicodeIntegrityError("QUESTION_MARK_NOT_VALID_TERMINAL_PUNCTUATION")
    return normalized


def verify_dataset_texts(rows: list[dict]) -> None:
    if not isinstance(rows, list) or not rows:
        raise UnicodeIntegrityError("DATASET_EMPTY_OR_INVALID")
    seen: set[str] = set()
    for row in rows:
        text = row.get("text") if isinstance(row, dict) else None
        verified = normalize_and_verify(text)
        if verified != text:
            raise UnicodeIntegrityError(f"TEXT_NOT_NFC:{row.get('id', '?')}")
        if text in seen:
            raise UnicodeIntegrityError(f"DUPLICATE_TEXT:{row.get('id', '?')}")
        seen.add(text)

