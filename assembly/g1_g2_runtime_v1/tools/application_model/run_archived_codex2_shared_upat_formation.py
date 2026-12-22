"""Run archived Codex2 UPat acquisition with Codex1 formation, read-only.

All archive members and the current Codex1 generator are copied to a temporary
directory. The Codex2 ZIP and its worktree are never modified.
"""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import sys
import tempfile
import zipfile

REPO = pathlib.Path(__file__).resolve().parents[4]
CAMPAIGN = REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
CODEX2 = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip")
EXPECTED_CODEX2_SHA = "5fd83795b24e8ac86ef910350fa0255cd4cf15b7bfcbe95f2d00533dd8377ee0"


def main() -> None:
    raw = CODEX2.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != EXPECTED_CODEX2_SHA:
        raise ValueError("CODEX2_REFERENCE_SHA_MISMATCH")

    with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory(prefix="codex2_upat_formation_") as td:
        if archive.testzip() is not None:
            raise ValueError("CODEX2_REFERENCE_CRC_FAILURE")
        root = pathlib.Path(td)
        members = archive.namelist()
        wheel_member = next(n for n in members if n.endswith("tinygrad-0.14.0-py3-none-any.whl"))
        wheel_root = root / "tinygrad_wheel"
        wheel_root.mkdir()
        with zipfile.ZipFile(io.BytesIO(archive.read(wheel_member))) as wheel:
            wheel.extractall(wheel_root)
        package_root = root / "obsidia_codex2"
        package_root.mkdir()
        package_prefix = "codex2_tinygrad_reverse/obsidia_codex2/"
        for member in members:
            if member.startswith(package_prefix) and member.endswith(".py"):
                rel = pathlib.PurePosixPath(member[len(package_prefix):])
                target = package_root.joinpath(*rel.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(member))

        # A minimal, temporary source archive gives the archived adapter the
        # exact current Codex1 generator bytes and their verifiable manifest.
        source = REPO / "assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py"
        source_bytes = source.read_bytes()
        source_hash = hashlib.sha256(source_bytes).hexdigest()
        source_member = "assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py"
        codex1_archive = root / "codex1-formation-source.zip"
        with zipfile.ZipFile(codex1_archive, "w", zipfile.ZIP_DEFLATED) as output:
            output.writestr(source_member, source_bytes)
            output.writestr("campaign/MANIFEST.sha256", f"{source_hash}  {source_member}\n")
        codex1_archive_hash = hashlib.sha256(codex1_archive.read_bytes()).hexdigest()

        sys.path[:0] = [str(wheel_root), str(root)]
        from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
        from obsidia_codex2.matcher_acquisition import acquire_active_pattern_profiles

        factory, formation_stats = load_codex1_formation_factory(
            codex1_archive, codex1_archive_hash, root / "codex1-reference"
        )
        result = acquire_active_pattern_profiles(max_variants_per_pattern=4, formation_plan_factory=factory)
        factory.close()

        artifact = {
            "schema": "IR_CODEX2_ARCHIVED_SHARED_UPAT_FORMATION_EXECUTION_V1",
            "codex2_archive": {"name": CODEX2.name, "sha256": actual_sha, "read_only": True,
                               "worktree_modified": False, "crc": "PASS", "tinygrad_wheel": wheel_member},
            "codex1_formation_source": {"path": str(source), "sha256": source_hash,
                                        "temporary_minimal_archive": True,
                                        "temporary_archive_sha256": codex1_archive_hash},
            "execution": {
                "status": result["status"],
                "tinygrad_native_upat_and_patternmatcher_executed": True,
                "max_variants_per_pattern": 4,
                "profiles": len(result["profiles"]),
                "matcher_counts": result["counts"],
                "formation_stats": formation_stats,
            },
            "qualification_boundary": (
                "Actual archived Tinygrad 0.14.0 PatternMatcher and UPat paths consumed candidates produced by the archived Codex2 adapter, "
                "whose schema witness worker executed the current Codex1 formation source. This bounded profile execution does not prove "
                "general semantic correctness of every rewrite or all non-singleton Cartesian assignments."
            ),
        }
        target = CAMPAIGN / "IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json"
        target.write_text(json.dumps(artifact, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"artifact": str(target), "matcher_counts": result["counts"],
                          "formation": formation_stats}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
