
"""Independent baseline/candidate execution adapter.

Only explicitly configured local images and
operator-selected oracle bundles are accepted.

No canonical repository mount, no network,
no candidate application, no method promotion.
"""

from pathlib import Path, PurePosixPath
from copy import deepcopy

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid

from .generic_native_obsidure import snapshot_target

from .native_verifier_runtime import (
    prepare_behavioral_verification,
)

from .independent_verification_contract import (
    reconcile_independent_verification_receipt,
)


HERE = Path(__file__).resolve().parent

POLICY_SHA256 = "18f809628d23761a7fba0b83bda5a210ad12390993e1b0731caed550c3440ad8"

MAX_DEPENDENCY_BYTES = 16 * 1024 * 1024
MAX_ORACLE_BYTES = 1024 * 1024
MAX_CASES = 64
MAX_OUTPUT_BYTES = 65536


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return _sha(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )


def _hold(reason, **details):
    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "candidate_source_applied": False,
        "canonical_write": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _root():
    for parent in HERE.parents:
        if (
            parent / "brody/orchestration/session_orchestrator.py"
        ).is_file():
            return parent.resolve()

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def load_execution_policy():
    raw = (
        HERE / "ISOLATED_BEHAVIORAL_POLICY.json"
    ).read_bytes()

    if _sha(raw) != POLICY_SHA256:
        raise ValueError("EXECUTION_POLICY_HASH_INVALID")

    return json.loads(raw)


# ==================================================
# 4. OPERATOR CONTROLLED BACKEND CONFIGURATION
# ==================================================

def resolve_local_backend():

    if os.environ.get(
        "OBSIDIA_F10_BEHAVIORAL_EXECUTION"
    ) != "1":
        return _hold("BEHAVIORAL_EXECUTION_NOT_ENABLED")

    backend = os.environ.get(
        "OBSIDIA_F10_CONTAINER_BACKEND"
    )

    if backend not in {"docker", "podman"}:
        return _hold("TRUSTED_CONTAINER_BACKEND_NOT_CONFIGURED")

    executable = shutil.which(backend)

    if not executable:
        return _hold("LOCAL_CONTAINER_CLIENT_UNAVAILABLE")

    image = os.environ.get(
        "OBSIDIA_F10_VERIFIER_IMAGE",
        "",
    )

    if not re.fullmatch(
        r"sha256:[0-9a-f]{64}",
        image,
    ):
        return _hold("PINNED_LOCAL_IMAGE_ID_REQUIRED")

    return {
        "status": "LOCAL_BACKEND_CONFIGURED",
        "backend": backend,
        "executable": str(Path(executable).resolve()),
        "image_id": image,
        "backend_trust_independently_certified": False,
    }


def _relative_path(value):

    if not isinstance(value, str) or not value:
        raise ValueError("BUNDLE_PATH_REQUIRED")

    if "\\" in value or ":" in value:
        raise ValueError("BUNDLE_PATH_INVALID")

    path = PurePosixPath(value)

    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or not path.parts
    ):
        raise ValueError("BUNDLE_PATH_ESCAPE")

    forbidden = {
        ".git",
        ".github",
        ".ssh",
        ".env",
        "credentials",
        "secrets",
        ".venv",
        "__pycache__",
    }

    if any(
        part.casefold() in forbidden
        for part in path.parts
    ):
        raise ValueError("BUNDLE_PATH_FORBIDDEN")

    return path


# ==================================================
# 5. SOURCE-PINNED ORACLE AND DEPENDENCY BUNDLE
# ==================================================

def load_operator_oracle_bundle(oracle_contract):

    configured = os.environ.get(
        "OBSIDIA_F10_ORACLE_DIRECTORY"
    )

    if not configured:
        raise ValueError("OPERATOR_ORACLE_DIRECTORY_REQUIRED")

    directory = Path(configured).resolve()

    if not directory.is_dir():
        raise ValueError("ORACLE_DIRECTORY_UNAVAILABLE")

    if directory == _root() or directory.is_relative_to(_root()):
        raise ValueError("EXTERNAL_ORACLE_DIRECTORY_REQUIRED")

    manifest_path = directory / "ORACLE_MANIFEST.json"

    manifest_raw = manifest_path.read_bytes()

    expected_manifest = os.environ.get(
        "OBSIDIA_F10_ORACLE_MANIFEST_SHA256",
        "",
    )

    if _sha(manifest_raw) != expected_manifest:
        raise ValueError("OPERATOR_ORACLE_MANIFEST_HASH_INVALID")

    manifest = json.loads(manifest_raw)

    if manifest.get("schema") != (
        "F10_OPERATOR_ORACLE_BUNDLE_V1"
    ):
        raise ValueError("ORACLE_BUNDLE_SCHEMA_INVALID")

    for key in (
        "oracle_id",
        "reference_sha256",
        "oracle_source_sha256",
        "case_ids",
    ):
        if manifest.get(key) != oracle_contract.get(key):
            raise ValueError("ORACLE_CONTRACT_DIVERGENCE:" + key)

    oracle_file = directory / "oracle.py"

    if oracle_file.is_symlink():
        raise ValueError("ORACLE_SYMLINK_FORBIDDEN")

    oracle_raw = oracle_file.read_bytes()

    if len(oracle_raw) > MAX_ORACLE_BYTES:
        raise ValueError("ORACLE_SOURCE_BUDGET_EXCEEDED")

    if _sha(oracle_raw) != manifest["oracle_source_sha256"]:
        raise ValueError("ORACLE_SOURCE_HASH_INVALID")

    dependencies = manifest.get("dependencies", {})

    if not isinstance(dependencies, dict):
        raise ValueError("ORACLE_DEPENDENCY_MAP_REQUIRED")

    if len(dependencies) > 256:
        raise ValueError("DEPENDENCY_COUNT_BUDGET")

    files = {}
    total = 0

    for relative, expected in dependencies.items():

        path = _relative_path(relative)

        if path.suffix not in {
            ".py", ".json", ".jsonl", ".txt"
        }:
            raise ValueError("DEPENDENCY_EXTENSION_UNSUPPORTED")

        original = directory / "dependencies" / relative

        resolved = original.resolve()

        if not resolved.is_relative_to(directory):
            raise ValueError("DEPENDENCY_RESOLUTION_ESCAPE")

        if original.is_symlink():
            raise ValueError("DEPENDENCY_SYMLINK_FORBIDDEN")

        raw = resolved.read_bytes()

        total += len(raw)

        if total > MAX_DEPENDENCY_BYTES:
            raise ValueError("DEPENDENCY_BYTE_BUDGET")

        if _sha(raw) != expected:
            raise ValueError("DEPENDENCY_HASH_INVALID:" + relative)

        files[relative] = raw

    return {
        "manifest_sha256": _sha(manifest_raw),
        "oracle_raw": oracle_raw,
        "dependencies": files,
        "reference_independence_certified": False,
    }


# ==================================================
# 6. BUILD TWO DISJOINT EXECUTION INPUTS
# ==================================================

def materialize_verification_variant(
    directory,
    files,
    oracle_bundle,
    case_id,
    variant,
):

    if variant not in {"BASELINE", "CANDIDATE"}:
        raise ValueError("VERIFICATION_VARIANT_INVALID")

    directory = Path(directory).resolve()

    directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    project = directory / "project"
    project.mkdir()

    dependencies = oracle_bundle["dependencies"]

    if set(dependencies) & set(files):
        raise ValueError("DEPENDENCY_TARGET_COLLISION")

    for relative, raw in dependencies.items():

        path = _relative_path(relative)

        target = project / path.as_posix()

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        target.write_bytes(raw)

    for relative, row in files.items():

        path = _relative_path(relative)

        if variant == "BASELINE":
            source = row["baseline_source"]

        else:
            source = row["candidate_source"]

        if source is None:
            continue

        target = project / path.as_posix()

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        target.write_bytes(source.encode("utf-8"))

    (directory / "oracle.py").write_bytes(
        oracle_bundle["oracle_raw"]
    )

    (directory / "case.json").write_text(
        json.dumps({"case_id": case_id}),
        encoding="utf-8",
    )

    return directory


# ==================================================
# 7. EXECUTE ONE CASE IN A LOCAL CONTAINER
# ==================================================

def run_isolated_case(
    backend,
    directory,
    timeout=60,
):

    if type(timeout) is not int or not 1 <= timeout <= 180:
        raise ValueError("VERIFICATION_TIMEOUT_INVALID")

    directory = Path(directory).resolve()

    # Each invocation uses a fresh container.
    # No canonical worktree is exposed.

    container_name = (
        "obsidia-f10-" + uuid.uuid4().hex
    )

    command = [

        backend["executable"],

        "run",

        "--rm",

        "--name", container_name,

        "--pull=never",

        "--network=none",

        "--read-only",

        "--cap-drop=ALL",

        "--security-opt=no-new-privileges",

        "--memory=512m",

        "--memory-swap=512m",

        "--cpus=1",

        "--pids-limit=64",

        "--user=65534:65534",

        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m",

        "--log-driver=none",

        "--mount",

        "type=bind,source="
        + str(directory)
        + ",target=/input,readonly",

        "--workdir=/input/project",

        "--env=PYTHONDONTWRITEBYTECODE=1",

        "--env=PYTHONNOUSERSITE=1",

        "--env=PYTHONPATH=/input/project",

        "--entrypoint=python",

        backend["image_id"],

        "-B",

        "/input/oracle.py",

        "/input/case.json",
    ]

    try:

        # Keep child output bounded in memory.
        # The oracle protocol is expressed by exit status,
        # not candidate-generated PASS strings.

        completed = subprocess.run(

            command,

            stdin=subprocess.DEVNULL,

            stdout=subprocess.DEVNULL,

            stderr=subprocess.DEVNULL,

            timeout=timeout,

            check=False,
        )

        code = completed.returncode

        # Oracle protocol:
        # 0 = reported PASS
        # 10 = reported assertion FAIL
        # all other exits = ERROR
        #
        # Exit status alone is not proof of oracle
        # integrity against deliberately adversarial code.

        status = (
            "PASS" if code == 0
            else "FAIL" if code == 10
            else "ERROR"
        )

        return {
            "status": status,
            "returncode": code,
            "fresh_container_requested": True,
            "network_disabled_requested": True,
            "read_only_input_requested": True,
            "oracle_integrity_independently_verified": False,
            "candidate_import_origin_verified": False,
        }

    except subprocess.TimeoutExpired:

        return {
            "status": "ERROR",
            "reason": "CONTAINER_EXECUTION_TIMEOUT",
        }

    finally:

        # Cleanup only the unique container created
        # for this execution.

        try:
            subprocess.run(
                [
                    backend["executable"],
                    "rm",
                    "-f",
                    container_name,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
        except Exception:
            pass


# ==================================================
# 8. COMPARE BASELINE AND CANDIDATE
# ==================================================

def run_isolated_behavioral_verification(
    construction,
    oracle_contract,
    *,
    timeout_per_case=60,
):

    try:

        load_execution_policy()

        backend = resolve_local_backend()

        if backend.get("status") != (
            "LOCAL_BACKEND_CONFIGURED"
        ):
            return backend

        if (
            type(timeout_per_case) is not int
            or not 1 <= timeout_per_case <= 180
        ):
            return _hold("VERIFICATION_TIMEOUT_INVALID")

        handoff = prepare_behavioral_verification(
            construction,
            oracle_contract,
        )

        if handoff.get("status") != (
            "BEHAVIORAL_VERIFICATION_HANDOFF_AVAILABLE"
        ):
            return handoff

        request = handoff["verification_request"]

        body = request["body"]

        cases = body["oracle_contract"]["case_ids"]

        if not 1 <= len(cases) <= MAX_CASES:
            return _hold("BEHAVIORAL_CASE_BUDGET_EXCEEDED")

        bundle = load_operator_oracle_bundle(
            body["oracle_contract"]
        )

        files = body["files"]

        before = {
            path: snapshot_target(path)["sha256"]
            for path in files
        }

        baseline = {}
        candidate = {}

        detailed = []

        with tempfile.TemporaryDirectory(
            prefix="f10_behavioral_"
        ) as directory:

            workspace = Path(directory)

            for index, case_id in enumerate(cases):

                for variant in (
                    "BASELINE",
                    "CANDIDATE",
                ):

                    location = (
                        workspace
                        / (str(index) + "_" + variant.lower())
                    )

                    materialize_verification_variant(
                        location,
                        files,
                        bundle,
                        case_id,
                        variant,
                    )

                    result = run_isolated_case(
                        backend,
                        location,
                        timeout=timeout_per_case,
                    )

                    if variant == "BASELINE":
                        baseline[case_id] = result["status"]

                    else:
                        candidate[case_id] = result["status"]

                    detailed.append({
                        "case_id": case_id,
                        "variant": variant,
                        "result": result,
                    })

        after = {
            path: snapshot_target(path)["sha256"]
            for path in files
        }

        if before != after:
            return _hold("CANONICAL_SOURCE_INTEGRITY_DIVERGENCE")

        receipt = {

            "schema":
                "F10_LOCAL_BEHAVIORAL_EXECUTION_RECEIPT_V1",

            "request_sha256":
                request["request_sha256"],

            "oracle_contract_sha256":
                body["oracle_contract_sha256"],

            "oracle_manifest_sha256":
                bundle["manifest_sha256"],

            "baseline_source_hashes": {
                path: row["baseline_sha256"]
                for path, row in files.items()
            },

            "candidate_source_hashes": {
                path: row["candidate_sha256"]
                for path, row in files.items()
            },

            "baseline_cases":
                baseline,

            "candidate_cases":
                candidate,

            "execution_details":
                detailed,

            "backend":
                backend["backend"],

            "image_id":
                backend["image_id"],

            "canonical_write":
                False,

            "candidate_source_applied":
                False,

            "method_promotion":
                False,

            "execution_independently_authenticated":
                False,
        }

        reconciliation = (
            reconcile_independent_verification_receipt(
                request,
                receipt,
            )
        )

        return {

            "schema":
                "F10_ISOLATED_BEHAVIORAL_RESULT_V1",

            "status":
                "LOCAL_BEHAVIORAL_EXECUTION_RECORDED",

            "verification_request":
                request,

            "static_verification":
                handoff["static_verification"],

            "execution_receipt":
                receipt,

            "execution_receipt_sha256":
                _digest(receipt),

            "reconciliation":
                reconciliation,

            "case_count":
                len(cases),

            "baseline_counts": {
                state: list(baseline.values()).count(state)
                for state in ("PASS", "FAIL", "ERROR", "HOLD")
            },

            "candidate_counts": {
                state: list(candidate.values()).count(state)
                for state in ("PASS", "FAIL", "ERROR", "HOLD")
            },

            "canonical_targets_preserved":
                True,

            "container_isolation_independently_certified":
                False,

            "candidate_import_origin_verified":
                False,

            "receipt_execution_authenticated":
                False,

            "independent_behavior_verified":
                False,

            "candidate_source_applied":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "canonical_write":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
