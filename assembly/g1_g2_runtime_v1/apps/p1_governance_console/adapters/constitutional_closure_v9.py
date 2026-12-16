"""Layer 3: Full Constitutional Corpus Closure & Cross-Universe Applicability (V9 Sections 3, 4, 6, 9, 10).

Verifies all 4 V0.3 source documents against SOURCE_MANIFEST_SHA256.json,
produces separate category counters without merging or reformulating entries,
and exposes sourced bidirectional links and cross-universe applicability.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..config.console_config import REPO_ROOT
from .constitutional_universe_v8 import (
    CONST_DIR,
    MANIFEST_SHA_PATH,
    SOURCES_V03_DIR,
    load_constitutional_universe,
)

DECISIONS_MD_PATH = REPO_ROOT / "P1_CONSOLIDATION" / "08_INTERVENTIONS_HUMAINES" / "DECISIONS_CONSTITUANTES_P1.md"

_EXPECTED_V03_FILES = (
    "OBSIDIA_01_Constitution_P1_V0.3.docx",
    "OBSIDIA_02_Dossier_Consultation_Juridique_V0.3.docx",
    "OBSIDIA_03_Archives_Constituantes_V0.3.docx",
    "Obsidia_P1_99_articles_Droit_francais.docx",
)


def get_constitutional_corpus_closure() -> dict[str, Any]:
    u = load_constitutional_universe()
    manifest_txt = MANIFEST_SHA_PATH.read_text(encoding="utf-8-sig") if MANIFEST_SHA_PATH.exists() else ""

    sources_status: list[dict[str, Any]] = []
    absent_sources: list[str] = []
    for fname in _EXPECTED_V03_FILES:
        p = SOURCES_V03_DIR / fname
        if p.exists() and p.is_file():
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            sources_status.append({
                "file": fname,
                "present": True,
                "size_bytes": p.stat().st_size,
                "sha256": sha,
                "manifest_match": sha.lower() in manifest_txt.lower(),
            })
        else:
            absent_sources.append(fname)
            sources_status.append({"file": fname, "present": False, "status": "SOURCE_ABSENTE"})

    decisions_d1_d12 = [
        {"id": f"D{i}", "status": "VALIDATED_PRINCIPLE_MATERIALIZATION_PENDING" if i <= 8 else "CONSTITUENT_DECISION_REQUIRED"}
        for i in range(1, 13)
    ]

    entries = u.get("entries", [])
    articles_99 = [e for e in entries if e["category"] == "ARTICLE" and e["number"].isdigit() and 1 <= int(e["number"]) <= 99]
    articles_bis = [e for e in entries if e["category"] == "ARTICLE" and not e["number"].isdigit()]
    dispositions_6 = [e for e in entries if e["category"] == "DISPOSITION"]

    lri = u.get("laws_rules_invariants", {})
    amap = u.get("architectural_map", {})

    return {
        "schema": "OBSIDIA_CONSTITUTIONAL_CORPUS_CLOSURE_V9",
        "constitution_mutation_allowed": False,
        "v03_sources": sources_status,
        "absent_sources": absent_sources,
        "category_counters": {
            "articles_1_to_99": len(articles_99),
            "articles_bis_to_septies": len(articles_bis),
            "dispositions_section": len(dispositions_6),
            "total_constitution_v03_entries": len(entries),
            "constituent_decisions_d1_d12": len(decisions_d1_d12),
            "structural_laws": len(lri.get("structural_laws", [])),
            "native_rules": len(lri.get("native_rules", [])),
            "invariants": len(lri.get("mathematical_invariants", [])),
            "layers_os0_os4": len(amap.get("layers", [])),
            "organs": len(amap.get("organs", [])),
        },
        "constituent_decisions": decisions_d1_d12,
        "decisions_source": str(DECISIONS_MD_PATH.relative_to(REPO_ROOT)).replace("\\", "/") if DECISIONS_MD_PATH.exists() else "SOURCE_ABSENTE",
        "bidirectional_chain_model": [
            "Disposition -> Loi",
            "Loi -> Règle",
            "Règle -> Invariant",
            "Invariant -> Contrat",
            "Contrat -> Composant natif",
            "Composant -> Opération",
            "Opération -> Preuve",
        ],
    }


def lookup_constitutional_applicability(kind: str, ref: str = "") -> dict[str, Any]:
    """Return sourced constitutional applicability for a product entity (documentary association only)."""
    k = kind.upper().strip()
    mapping = {
        "ORGANIZATION": {"articles": ["ART-29", "ART-31", "ART-32", "ART-56"], "rules": ["RULE-ORG-NON-OVERRIDE"], "note": "Une organisation ne peut neutraliser les invariants P1."},
        "ACTOR": {"articles": ["ART-31", "ART-32", "ART-56", "ART-77"], "rules": ["RULE-KX108"], "note": "Casquettes individuelles/organisationnelles et mandats bornés."},
        "MISSION": {"articles": ["ART-6", "ART-7", "ART-29", "ART-84"], "rules": ["RULE-KX108", "RULE-SIGMA"], "note": "Contrat de mission non modifiable unilatéralement."},
        "OPERATION": {"articles": ["ART-2", "ART-6", "ART-91", "ART-99"], "rules": ["RULE-KX108"], "note": "Admissibilité exclusive KX108_ONLY."},
        "OPTIMIZATION": {"articles": ["ART-4", "ART-7", "ART-10"], "rules": ["RULE-SIGMA"], "note": "Analyse consultative BUILD08 sans autorisation automatique."},
        "ENGINEERING_CONTRACT": {"articles": ["ART-2", "ART-6", "ART-91"], "rules": ["RULE-KX108"], "note": "Patch NOT_APPLIED, autorisation NOT_GRANTED."},
        "PROOF": {"articles": ["ART-6", "ART-35", "ART-91"], "rules": ["RULE-KX108"], "note": "Preuve tracée vers mission/opération sans auto-certification."},
    }
    matched = mapping.get(k)
    if not matched:
        return {"ok": False, "status": "INDETERMINATE", "kind": k, "ref": ref, "is_native_control_invocation": False}
    return {
        "ok": True,
        "kind": k,
        "ref": ref,
        "is_native_control_invocation": False,
        "association_type": "DOCUMENTARY_ASSOCIATION_NOT_NATIVE_INVOCATION",
        **matched,
    }
