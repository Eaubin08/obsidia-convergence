"""Layer 3: Comprehensive Constitutional Universe Adapter (V8 Complement).

Extracts all 105 verbatim entries (99 articles + 6 dispositions) directly from
P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx
without rewriting, summarizing, or mutating any constitutional source.
"""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..config.console_config import REPO_ROOT

CONST_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "01_CONSTITUTION"
SOURCES_V03_DIR = CONST_DIR / "SOURCES_REFERENCE_V03"
DOCX_V03_PATH = SOURCES_V03_DIR / "OBSIDIA_01_Constitution_P1_V0.3.docx"
MANIFEST_SHA_PATH = SOURCES_V03_DIR / "SOURCE_MANIFEST_SHA256.json"
IMPL_MATRIX_PATH = CONST_DIR / "CONSTITUTION_IMPLEMENTATION_MATRIX.md"
ARCH_MAP_PATH = REPO_ROOT / "P1_CONSTITUTION_ARCHITECTURE_MAPPING.md"


def _sha256_text(txt: str) -> str:
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def _extract_docx_paragraphs(docx_path: Path) -> list[str]:
    with zipfile.ZipFile(docx_path) as zf:
        xml_data = zf.read("word/document.xml")
    root = ET.fromstring(xml_data)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paras = ["".join(t.text or "" for t in p.findall(".//w:t", ns)).strip() for p in root.findall(".//w:p", ns)]
    return [p for p in paras if p]


def _classify_native_mapping(num_str: str, category: str) -> dict[str, Any]:
    """Map canonical article/disposition number to established native P1 components from R07/R08/S13."""
    base_num = int(re.match(r"\d+", num_str).group(0)) if re.match(r"\d+", num_str) else 0
    if category == "DISPOSITION":
        return {
            "layer": "OS0/CONSTITUTION",
            "component": "P1_CONSOLIDATION / DECISIONS_CONSTITUANTES",
            "contract": "TRANSITIONAL_DISPOSITION_CANDIDATE",
            "native_function": "obsidia_constitutional_jurisdiction_v1",
            "tests": ["tests/integration/test_p1_r07e_disposition_closure.py"],
            "real_status": "CONSTITUENT_DECISION_REQUIRED",
            "blockers": ["Ratification & décisions constituantes"],
        }
    if 29 <= base_num <= 36:
        return {
            "layer": "OS2/OS3",
            "component": "Genesis / C655 / C875 / KX108",
            "contract": "SEPARATION_OF_POWERS_AND_NON_TRANSITIVITY",
            "native_function": "obsidia_kx108_decision_store + obsidia_p1_authority_registry_extension_v1",
            "tests": ["tests/integration/test_p1_s4_authority_chain_v1.py", "tests/integration/test_p1_s12_authority_jurisdiction_convergence.py"],
            "real_status": "FUNCTIONALLY_DEMONSTRATED",
            "blockers": ["EAH exact human approval", "C132 independent verification"],
        }
    if 55 <= base_num <= 70:
        return {
            "layer": "OS1/OS3",
            "component": "C875 Juridictions / HOLD actif & passif / Flux",
            "contract": "OBSIDIA_CONSTITUTIONAL_JURISDICTION_CANDIDATE_V1",
            "native_function": "scripts/obsidia_constitutional_jurisdiction_v1.py",
            "tests": ["tests/integration/test_p1_s11_native_mandate_lifecycle.py"],
            "real_status": "CONNECTED_NOT_DEMONSTRATED",
            "blockers": ["Consentement / fondement authentifié", "Règle de transfert reconnue"],
        }
    if 77 <= base_num <= 90:
        return {
            "layer": "OS2/OS4",
            "component": "Genesis / C655 / C875 / Mémoire",
            "contract": "MANDATE_LIFECYCLE_AND_DELEGATION",
            "native_function": "scripts/obsidia_p1_genesis_g4q_v1.py",
            "tests": ["tests/integration/test_p1_s22_c655_contextual_mandate_controls.py"],
            "real_status": "IMPLEMENTED_NOT_CONNECTED",
            "blockers": ["Événement souverain de révocation"],
        }
    if 91 <= base_num <= 99:
        return {
            "layer": "OS3/OS4",
            "component": "PRE / KX108 / POST / Binder / C675",
            "contract": "CAUSALITY_AND_TECHNICAL_AUTHORITY_LIMITS",
            "native_function": "scripts/obsidia_governed_execution_driver_v0.py",
            "tests": ["tests/cli/test_kx108_pre_execution_gate_v0.py", "tests/cli/test_kx108_post_pre_binding_v0.py"],
            "real_status": "CONNECTED_NOT_DEMONSTRATED",
            "blockers": ["C132 measurements NOT_PROVIDED", "Binder / POST not reached"],
        }
    return {
        "layer": "OS0/OS4",
        "component": "Sigma / GuardX108 / C132 / Brody / Obsidure",
        "contract": "OBSIDIA-CONSTITUTION-V0.3-CANDIDATE",
        "native_function": "obsidia_governance_runtime_v1.py",
        "tests": ["tests/integration/test_p1_r08_vertical_convergence.py"],
        "real_status": "CONTRACT_DEFINED",
        "blockers": ["Ratification constitutionnelle V0.3"],
    }


@lru_cache(maxsize=1)
def load_constitutional_universe() -> dict[str, Any]:
    if not DOCX_V03_PATH.exists():
        return {
            "schema": "OBSIDIA_CONSTITUTIONAL_UNIVERSE_V8",
            "source_status": "SOURCE_ABSENTE",
            "checked_path": str(DOCX_V03_PATH),
            "entries_count": 0,
            "entries": [],
        }

    paras = _extract_docx_paragraphs(DOCX_V03_PATH)
    header_re = re.compile(r"^(Article|Disposition)\s+(\d+(?:\s+(?:bis|ter|quater|quinquies|sexies|septies))?)\s*[—–-]\s*(.+)$", re.IGNORECASE)

    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    body_lines: list[str] = []

    def _flush() -> None:
        nonlocal current, body_lines
        if current is not None:
            full_text = current["header"] + ("\n" + "\n".join(body_lines) if body_lines else "")
            current["verbatim_text"] = full_text
            current["text_sha256"] = _sha256_text(full_text)
            entries.append(current)
            current = None
            body_lines = []

    for p in paras:
        m = header_re.match(p)
        if m:
            _flush()
            cat_raw = m.group(1).upper()
            num_raw = m.group(2).strip()
            title_raw = m.group(3).strip()
            prefix = "DISP" if cat_raw == "DISPOSITION" else "ART"
            cid = f"{prefix}-{num_raw.replace(' ', '_')}"
            mapping = _classify_native_mapping(num_raw, cat_raw)
            current = {
                "canonical_id": cid,
                "category": cat_raw,
                "number": num_raw,
                "title": title_raw,
                "header": p,
                "version": "V0.3-CANDIDATE",
                "source": str(DOCX_V03_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
                "scope": "UNIVERSAL_P1",
                "jurisdiction": "OBSIDIA-CONSTITUTION-V0.3-CANDIDATE",
                "competent_authority": "KX108_ONLY / CONSTITUENT",
                **mapping,
            }
        elif current is not None:
            body_lines.append(p)
    _flush()

    source_sha = hashlib.sha256(DOCX_V03_PATH.read_bytes()).hexdigest()
    manifest_verified = False
    if MANIFEST_SHA_PATH.exists():
        try:
            m_txt = MANIFEST_SHA_PATH.read_text(encoding="utf-8-sig")
            manifest_verified = source_sha.lower() in m_txt.lower()
        except Exception:
            manifest_verified = False

    laws_rules_invariants = {
        "structural_laws": [
            {"id": "LAW-01", "name": "Séparation des pouvoirs & non-transitivité", "articles": ["ART-29..ART-36"]},
            {"id": "LAW-02", "name": "Non-substitution des référentiels", "articles": ["ART-7"]},
            {"id": "LAW-03", "name": "Distinction intention / action / conséquence", "articles": ["ART-6"]},
        ],
        "native_rules": [
            {"id": "RULE-KX108", "name": "KX108_ONLY détient l'admissibilité souveraine", "component": "KX108"},
            {"id": "RULE-SIGMA", "name": "Sigma reste strictement consultatif", "component": "Sigma"},
            {"id": "RULE-ORG-NON-OVERRIDE", "name": "Une organisation ne peut neutraliser les invariants constitutionnels", "component": "C875"},
        ],
        "mathematical_invariants": [
            {"id": "INV-01", "name": "KX108_ONLY = TRUE"},
            {"id": "INV-02", "name": "FRONTEND_AUTHORITY = NONE"},
            {"id": "INV-03", "name": "CONSTITUTION_MUTATION = FALSE"},
            {"id": "INV-04", "name": "NO_CLIENT_REAL_EFFECT = TRUE"},
            {"id": "INV-05", "name": "RELEASE = HOLD"},
        ],
    }

    architectural_map = {
        "layers": ["OS0", "OS1", "OS2", "OS3", "OS4"],
        "organs": [
            "Genesis", "G4P", "G4Q", "C655", "C675", "C875", "C132",
            "EAH", "Binder", "PRE", "KX108", "POST", "Brody", "Sigma", "Obsidure", "Mémoire",
        ],
        "organizational_charters": {
            "override_constitutional_invariants_allowed": False,
            "new_charter_status": "CANDIDATE_SUBJECT_TO_NATIVE_CONTRACTS",
        },
    }

    return {
        "schema": "OBSIDIA_CONSTITUTIONAL_UNIVERSE_V8",
        "source_status": "SOURCE_VERIFIED" if manifest_verified else "SOURCE_LOADED",
        "constitution_mutation_allowed": False,
        "source_docx": str(DOCX_V03_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "source_docx_sha256": source_sha,
        "manifest_verified": manifest_verified,
        "entries_count": len(entries),
        "articles_count": sum(1 for e in entries if e["category"] == "ARTICLE"),
        "dispositions_count": sum(1 for e in entries if e["category"] == "DISPOSITION"),
        "entries": entries,
        "laws_rules_invariants": laws_rules_invariants,
        "architectural_map": architectural_map,
    }
