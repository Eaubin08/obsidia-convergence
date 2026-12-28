"""Historical Repair Request Router & Obsidure Repair Contract (V4 recovery).

Recovered from:
  - obsidia-brody/periphery/agents/obsidure_repair_contract.py
  - obsidia-brody/apps/obsidia_api/brody_repair_request_router.py
  - obsidia-brody/apps/obsidia_api/brody_domain_raccord_adapter.py (has_code_debug_request)

Readonly, advisory, non-sovereign: emits structured RepairRequest(origin='BRODY')
only when a concrete code_debug / diagnostic intent is observed.
Never writes, never patches, never decides (KX108_ONLY).
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPAIR_BOUNDARY: Dict[str, Any] = {
    "decision_authority": "KX108_ONLY",
    "emits_act": False,
    "emits_verdict": False,
    "kernel_mutation": False,
    "memory_write": False,
    "canonical_write": False,
    "auto_apply": False,
    "auto_commit": False,
    "auto_push": False,
    "sandbox_mode": "HUMAN_APPROVED_WRITE",
    "external_engine_role": "PROPOSE_ONLY",
}

REPAIR_ROUTER_BOUNDARY: Dict[str, Any] = dict(REPAIR_BOUNDARY)

PROTECTED_INFIXES_REPAIR: Tuple[str, ...] = (
    "server.kernel.sealed.cjs",
    "proofs/V18_",
    "proofs/lean/57_preuves",
    "merkle_seal.json",
    "rfc3161",
)

_EXCERPT_MAX_CHARS = 20000
_OBJECTIVE_MAX_CHARS = 65536
_REPAIR_INTENTS = frozenset({"code_debug", "repair_request", "diagnostic_code"})
_REPAIR_RISK_FLAGS = frozenset({"code_debug"})

_ERROR_SIGNAL_PATTERNS: List[tuple[str, str]] = [
    ("TRACEBACK", r"Traceback \(most recent call last\):[\s\S]{0,1500}"),
    ("PY_EXCEPTION", r"\b[A-Z]\w*(?:Error|Exception)\b(?:\s*:\s*[^\n]{0,200})?"),
    ("PYTEST_FAILURE", r"\b(?:FAILED|ERROR)\s+[\w/\\.]+::[\w\[\]\-]+[^\n]{0,200}"),
    ("HTTP_STATUS", r"\b(?:HTTP\s*)?(?:404|409|422|500|502|503)\b[^\n]{0,120}"),
    ("LEAN_ERROR", r"\berror:\s*[^\n]{0,200}"),
    ("ASSERTION", r"\bAssertionError\b[^\n]{0,200}"),
]

_PATH_PATTERN = re.compile(
    r"(?<![\w/\\.])((?:[\w\-\.]+[/\\])+[\w\-\.]+\.(?:py|lean|json|md|yaml|yml|toml))"
)


class FailureMode:
    NO_ARTIFACT_PRODUCED = "NO_ARTIFACT_PRODUCED"
    CONFORMITY_VIOLATION = "CONFORMITY_VIOLATION"
    BUILD_ERROR = "BUILD_ERROR"
    SEMANTIC_REPAIR_REQUIRED = "SEMANTIC_REPAIR_REQUIRED"
    MAX_ATTEMPTS_REACHED = "MAX_ATTEMPTS_REACHED"
    ROUTE_INCAPABLE = "ROUTE_INCAPABLE"
    UNKNOWN = "UNKNOWN"

    ALL: Tuple[str, ...] = (
        NO_ARTIFACT_PRODUCED,
        CONFORMITY_VIOLATION,
        BUILD_ERROR,
        SEMANTIC_REPAIR_REQUIRED,
        MAX_ATTEMPTS_REACHED,
        ROUTE_INCAPABLE,
        UNKNOWN,
    )


def assert_repair_boundary(payload: Dict[str, Any]) -> None:
    for key, expected in REPAIR_BOUNDARY.items():
        if key in payload and payload[key] != expected:
            raise ValueError(f"Frontière violée : {key}={payload[key]!r} (attendu {expected!r})")


def is_protected_repair_path(path_str: str) -> bool:
    norm = str(path_str).replace("\\", "/").lower()
    return any(infx.lower() in norm for infx in PROTECTED_INFIXES_REPAIR)


@dataclass
class ErrorContextRecord:
    attempt: int = 0
    error_type: str = "UNKNOWN"
    raw_details: str = ""
    target_path: str = ""
    build_stderr: str = ""
    first_error_line: str = ""
    violated_keywords: List[str] = field(default_factory=list)
    mutation_directive: str = ""
    recommended_strategy: str = ""


@dataclass
class RepairRequest:
    request_id: str = field(default_factory=lambda: f"rr_{uuid.uuid4().hex[:12]}")
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    origin: str = "BRODY"
    objective: str = ""
    failure_mode: str = FailureMode.UNKNOWN
    summary: str = ""
    error_contexts: List[ErrorContextRecord] = field(default_factory=list)
    repo_targets: List[str] = field(default_factory=list)
    target_excerpts: Dict[str, str] = field(default_factory=dict)
    attempts_spent: int = 0
    sandbox_dir: str = ""
    tests_hint: List[str] = field(default_factory=list)
    boundary: Dict[str, Any] = field(default_factory=lambda: dict(REPAIR_BOUNDARY))

    def __post_init__(self) -> None:
        if self.failure_mode not in FailureMode.ALL:
            self.failure_mode = FailureMode.UNKNOWN
        assert_repair_boundary(self.boundary)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()


def has_code_debug_request(text: str) -> bool:
    low = _fold(text)
    return any(
        term in low
        for term in (
            "pytest", "fastapi", "traceback", "exception", "bug", "debug",
            "erreur python", "stacktrace", "stack trace", "reparer le code",
            "diagnostiquer l'erreur", "repairrequest",
        )
    )


def is_repair_intent(
    message: str,
    ir_intent: str = "",
    risk_flags: Optional[List[str]] = None,
) -> bool:
    if str(ir_intent or "").strip().lower() in _REPAIR_INTENTS:
        return True
    if set(str(f).lower() for f in (risk_flags or [])) & _REPAIR_RISK_FLAGS:
        return True
    return has_code_debug_request(message)


def extract_repo_targets(message: str, repo_root: Optional[Path] = None) -> List[str]:
    root = repo_root or Path(__file__).resolve().parents[2]
    targets: List[str] = []
    for raw in _PATH_PATTERN.findall(message or ""):
        norm = raw.replace("\\", "/").lstrip("./")
        if norm in targets or is_protected_repair_path(norm):
            continue
        if (root / norm).is_file():
            targets.append(norm)
    return targets[:20]


def extract_error_signals(message: str) -> List[ErrorContextRecord]:
    records: List[ErrorContextRecord] = []
    text = message or ""
    seen: set = set()
    for kind, pattern in _ERROR_SIGNAL_PATTERNS:
        for match in re.finditer(pattern, text):
            snippet = match.group(0).strip()
            key = (kind, snippet[:120])
            if key in seen:
                continue
            seen.add(key)
            records.append(
                ErrorContextRecord(
                    attempt=0,
                    error_type=f"BRODY_OBSERVED_{kind}",
                    raw_details=snippet[:2000],
                    first_error_line=snippet.splitlines()[0][:400] if snippet else "",
                    mutation_directive="ESCALATE_TO_EXTERNAL_REPAIR",
                    recommended_strategy="EXTERNAL_REASONING",
                )
            )
            if len(records) >= 12:
                return records
    return records


def build_repair_request_from_message(
    message: str,
    ir_intent: str = "",
    risk_flags: Optional[List[str]] = None,
    repo_root: Optional[Path] = None,
    include_excerpts: bool = True,
) -> Optional[RepairRequest]:
    if not is_repair_intent(message, ir_intent, risk_flags):
        return None

    root = repo_root or Path(__file__).resolve().parents[2]
    targets = extract_repo_targets(message, root)
    signals = extract_error_signals(message)

    if signals:
        failure_mode = FailureMode.BUILD_ERROR
    elif targets:
        failure_mode = FailureMode.SEMANTIC_REPAIR_REQUIRED
    else:
        failure_mode = FailureMode.ROUTE_INCAPABLE

    excerpts: Dict[str, str] = {}
    if include_excerpts:
        for rel in targets:
            f = root / rel
            try:
                excerpts[rel] = f.read_text(encoding="utf-8", errors="replace")[:_EXCERPT_MAX_CHARS]
            except Exception:
                continue

    summary = " | ".join([
        f"failure_mode={failure_mode}",
        f"repo_targets={len(targets)}",
        f"error_signals={len(signals)}",
        "origin=BRODY (retrieval seul insuffisant — diagnostic de code requis)",
    ])

    return RepairRequest(
        origin="BRODY",
        objective=str(message or "")[:_OBJECTIVE_MAX_CHARS],
        failure_mode=failure_mode,
        summary=summary,
        error_contexts=signals,
        repo_targets=targets,
        target_excerpts=excerpts,
        attempts_spent=0,
        sandbox_dir="",
        tests_hint=[],
    )


def attach_repair_request(
    response: Dict[str, Any],
    message: str,
    ir_intent: str = "",
    risk_flags: Optional[List[str]] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    try:
        request = build_repair_request_from_message(message, ir_intent, risk_flags, repo_root)
    except Exception as exc:
        response["repair_request"] = None
        response["repair_route_status"] = f"REPAIR_ROUTE_ERROR: {type(exc).__name__}"
        return response

    if request is None:
        response["repair_request"] = None
        response["repair_route_status"] = "NOT_A_REPAIR_INTENT"
        return response

    response["repair_request"] = request.to_dict()
    response["repair_route_status"] = "REPAIR_REQUEST_EMITTED"
    response["repair_boundary"] = dict(REPAIR_ROUTER_BOUNDARY)
    return response


__all__ = [
    "REPAIR_BOUNDARY",
    "REPAIR_ROUTER_BOUNDARY",
    "FailureMode",
    "ErrorContextRecord",
    "RepairRequest",
    "assert_repair_boundary",
    "is_protected_repair_path",
    "has_code_debug_request",
    "is_repair_intent",
    "extract_repo_targets",
    "extract_error_signals",
    "build_repair_request_from_message",
    "attach_repair_request",
]
