"""Layer 3: Real Campaign Report Importer & Extractor (V6 Section 7).

Preserves original raw_text untouched, extracts structured metadata separately,
flags uncertain extractions, and marks unverified reports as DECLARATION_ONLY.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any


def import_real_campaign_report(
    *,
    campaign_id: str,
    project_id: str,
    origin: str,
    raw_text: str,
    declared_date: str = "",
    branch: str = "",
    commit: str = "",
    milestone: str = "",
    associated_contract: str = "",
    verified_proofs: list[str] | None = None,
) -> dict[str, Any]:
    raw_sha = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()

    # Non-destructive heuristic extraction kept strictly separate from raw_text
    commit_match = commit or (re.search(r"\b([0-9a-f]{7,40})\b", raw_text).group(1) if re.search(r"\b([0-9a-f]{7,40})\b", raw_text) else "UNCERTAIN")
    tests_match = re.findall(r"\b(\d+\s*(?:PASS|FAIL|SKIP))\b", raw_text, flags=re.IGNORECASE)
    sha_matches = re.findall(r"\b([0-9a-f]{64})\b", raw_text, flags=re.IGNORECASE)
    uncertainties: list[str] = []
    if commit_match == "UNCERTAIN":
        uncertainties.append("commit_non_identifie")
    if not branch:
        uncertainties.append("branch_non_declaree")
    if not tests_match:
        uncertainties.append("tests_non_extraits")

    has_verified_proofs = bool(verified_proofs)
    verification_state = "PROOFS_VERIFIED" if has_verified_proofs else "DECLARATION_ONLY"

    return {
        "campaign_id": campaign_id,
        "project_id": project_id,
        "origin": origin,
        "declared_date": declared_date or datetime.now(timezone.utc).isoformat(),
        "raw_text": raw_text,
        "raw_text_sha256": raw_sha,
        "extracted_metadata": {
            "branch": branch or "UNCERTAIN",
            "commit": commit_match,
            "milestone": milestone or "UNCERTAIN",
            "tests_reported": tests_match,
            "fingerprints_found": sha_matches[:20],
            "associated_contract": associated_contract or "NONE",
            "uncertain_fields": uncertainties,
        },
        "verification_state": verification_state,
        "verified_proofs": verified_proofs or [],
        "is_sovereign_verdict": False,
    }
