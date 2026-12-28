"""Package the audited historical P1 model pack plus the current campaign delta."""
from __future__ import annotations

import difflib
import hashlib
import os
import shutil
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
BASE = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_APPLICATION_MODELS_REVERSE_20261215.zip"
OUTPUT_NAME = "P1_TRANSLATOR_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215.zip"
OUTPUT = VALIDATION / OUTPUT_NAME
DOWNLOADS = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Downloads" / OUTPUT_NAME

REPLACE = {
    "assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py": RUNTIME / "obsidia_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_gobject_introspection_probe_v1.py": RUNTIME / "obsidia_gobject_introspection_probe_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py": RUNTIME / "tests/integration/test_application_model_discovery_v1.py",
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json": ROOT / "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md": ROOT / "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    "P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json": ROOT / "P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json",
}
ADD_FILES = {
    "assembly/g1_g2_runtime_v1/obsidia_atspi_accessibility_probe_v1.py": RUNTIME / "obsidia_atspi_accessibility_probe_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_dbus_lab_service_v1.py": RUNTIME / "obsidia_dbus_lab_service_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_dbus_native_validate_v1.py": RUNTIME / "obsidia_dbus_native_validate_v1.py",
    "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json": RUNTIME / "contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
    "assembly/g1_g2_runtime_v1/tools/application_model/finalize_application_model_campaign_v1.py": RUNTIME / "tools/application_model/finalize_application_model_campaign_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/package_application_model_campaign_v1.py": RUNTIME / "tools/application_model/package_application_model_campaign_v1.py",
}
REPORTS = (
    "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
    "P1_WINMD_FAMILY_PROFILE_20261215.json",
    "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
    "P1_ATSPI_ENVIRONMENT_CAPTURE_20261215.json",
    "P1_DBUS_SYNTHETIC_LAB_TRACE_20261215.json",
    "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
    "P1_APPLICATION_MODELS_CONSOLIDATED_JUNIT_20261215.xml",
    "P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json",
    "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md",
    "P1_USER_PATHWAY_MATRIX_20261215.md",
    "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md",
    "P1_APPLICATION_REVERSE_MATRIX_20261215.md",
    "P1_APPLICATION_BLOCKER_MATRIX_20261215.md",
    "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
    "P1_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215_REPORT.md",
    "CHECKPOINT_GLOBAL_PRE_APPLICATION_MODELS_MIXED_ENCODING_20261215.json",
    "CHECKPOINT_GLOBAL_APPLICATION_MODELS_DELTA_20261215.json",
)
DIFF_PATH = VALIDATION / "P1_APPLICATION_MODELS_OPERATIONAL_ATSPI_CONVERGENCE_20261215.diff"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_diff(base_zip: zipfile.ZipFile) -> bytes:
    diff_map = dict(REPLACE)
    diff_map.update(ADD_FILES)
    diff_map.update({f"P1_CONSOLIDATION/07_VALIDATION/{name}": VALIDATION / name for name in REPORTS})
    chunks = ["# Full source and governance delta against audited base pack\n",
              f"# base={BASE.name}\n"]
    for arcname, local in sorted(diff_map.items()):
        new = local.read_bytes()
        old = base_zip.read(arcname) if arcname in base_zip.namelist() else b""
        try:
            old_text = old.decode("utf-8-sig").splitlines(keepends=True)
            new_text = new.decode("utf-8-sig").splitlines(keepends=True)
        except UnicodeDecodeError:
            chunks.append(f"\n# Binary payload changed or added: {arcname}; SHA256={sha(new)}; bytes={len(new)}\n")
            continue
        if old == new:
            continue
        chunks.append(f"\n# File: {arcname}\n")
        chunks.extend(difflib.unified_diff(old_text, new_text,
                                           fromfile=f"base/{arcname}" if old else "/dev/null",
                                           tofile=f"current/{arcname}", lineterm="\n"))
    DIFF_PATH.write_text("".join(chunks), encoding="utf-8")
    return DIFF_PATH.read_bytes()


def main() -> None:
    expected_base = "452e4c2ad91efaa67aba64bd96668b7980ee4b39e0da640b531a0bc2eef36dda"
    if sha(BASE.read_bytes()) != expected_base:
        raise RuntimeError("BASE_AUDITED_ZIP_HASH_MISMATCH")
    VALIDATION.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(BASE, "r") as source:
        if source.testzip() is not None:
            raise RuntimeError("BASE_ZIP_CRC_FAILURE")
        base_manifest = source.read("MANIFEST.sha256")
        build_diff(source)
        replacements = dict(REPLACE)
        additions = dict(ADD_FILES)
        additions["P1_CONSOLIDATION/07_VALIDATION/MANIFEST_PREVIOUS_AUDITED.sha256"] = None
        additions["P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODELS_OPERATIONAL_ATSPI_CONVERGENCE_20261215.diff"] = DIFF_PATH
        for name in REPORTS:
            arc = f"P1_CONSOLIDATION/07_VALIDATION/{name}"
            additions[arc] = VALIDATION / name
        material: dict[str, bytes] = {}
        for item in source.infolist():
            if item.filename in replacements:
                continue
            material[item.filename] = source.read(item.filename)
        for arcname, local in {**replacements, **additions}.items():
            if local is None:
                material[arcname] = base_manifest
            else:
                if not local.is_file():
                    raise RuntimeError(f"PACKAGE_SOURCE_MISSING:{local}")
                material[arcname] = local.read_bytes()
        # Add the exact source checkpoint backup, current reports and profile JSONs.
        manifest_lines = [f"{sha(data)}  {name}" for name, data in sorted(material.items()) if name != "MANIFEST.sha256"]
        material["MANIFEST.sha256"] = ("\n".join(manifest_lines) + "\n").encode("ascii")
        temp = OUTPUT.with_suffix(".zip.tmp")
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as target:
            for name, data in sorted(material.items()):
                target.writestr(name, data)
        os.replace(temp, OUTPUT)
    with zipfile.ZipFile(OUTPUT, "r") as archive:
        if archive.testzip() is not None:
            raise RuntimeError("FINAL_ZIP_CRC_FAILURE")
        manifest = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        if len(manifest) != len(archive.namelist()) - 1:
            raise RuntimeError("FINAL_MANIFEST_ENTRY_COUNT_MISMATCH")
        for line in manifest:
            digest, name = line.split("  ", 1)
            if sha(archive.read(name)) != digest:
                raise RuntimeError(f"FINAL_MANIFEST_HASH_MISMATCH:{name}")
        refs = ["P1_CONSOLIDATION/07_VALIDATION/P1_UIA_RUN_TRACES/8ca9e4dab3f744feb3da55518c819187.json",
                "P1_CONSOLIDATION/07_VALIDATION/P1_UIA_RUN_TRACES/ac62101ef86849259e56f0a67cbfce11.json",
                "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json",
                "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json"]
        missing = [ref for ref in refs if ref not in archive.namelist()]
        if missing:
            raise RuntimeError(f"PACKAGE_INTERNAL_REFERENCES_MISSING:{missing}")
        run_junit = ET.fromstring(archive.read("P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODELS_CONSOLIDATED_JUNIT_20261215.xml"))
        suites = [run_junit] if run_junit.tag == "testsuite" else list(run_junit.findall("testsuite"))
        test_count = sum(int(suite.get("tests", 0)) for suite in suites)
        failure_count = sum(int(suite.get("failures", 0)) for suite in suites)
        error_count = sum(int(suite.get("errors", 0)) for suite in suites)
        skipped_count = sum(int(suite.get("skipped", 0)) for suite in suites)
        if (test_count != 61 or failure_count != 0 or error_count != 0 or skipped_count != 0):
            raise RuntimeError("PACKAGE_JUNIT_SUMMARY_MISMATCH")
    DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT, DOWNLOADS)
    zip_hash = sha(OUTPUT.read_bytes())
    (VALIDATION / f"{OUTPUT_NAME}.sha256").write_text(f"{zip_hash}  {OUTPUT_NAME}\n", encoding="ascii")
    (DOWNLOADS.parent / f"{OUTPUT_NAME}.sha256").write_text(f"{zip_hash}  {OUTPUT_NAME}\n", encoding="ascii")
    print(f"entries={len(zipfile.ZipFile(OUTPUT).namelist())} sha256={zip_hash} output={OUTPUT} downloads={DOWNLOADS}")


if __name__ == "__main__":
    main()
