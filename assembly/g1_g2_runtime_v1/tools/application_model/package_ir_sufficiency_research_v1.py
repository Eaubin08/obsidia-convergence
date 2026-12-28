"""Package the complete application-model baseline and Codex 1 IR research delta."""
from __future__ import annotations

import difflib
import hashlib
import os
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
RESEARCH = VALIDATION / "P1_IR_SUFFICIENCY_20261215"
BASE = VALIDATION / "P1_TRANSLATOR_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215.zip"
BASE_SHA256 = "0916977695d8bc6c4ba67bfdf63a7ef4825487ede8b295fc5b55093c5ec1cfb3"
NAME = "P1_TRANSLATOR_CODEX1_IR_SUFFICIENCY_APPLICATION_REVERSE_CONVERGENCE_20261215.zip"
OUTPUT = VALIDATION / NAME
DOWNLOADS = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Downloads" / NAME
DIFF = VALIDATION / "P1_IR_SUFFICIENCY_RESEARCH_DIFF_20261215.diff"

REPLACE = {
    "assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py": RUNTIME / "obsidia_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json": RUNTIME / "contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
    "assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py": RUNTIME / "tests/integration/test_application_model_discovery_v1.py",
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json": ROOT / "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md": ROOT / "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    "P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json": ROOT / "P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json",
}
REPLACE_VALIDATION = (
    "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md",
    "P1_USER_PATHWAY_MATRIX_20261215.md",
    "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md",
    "P1_APPLICATION_REVERSE_MATRIX_20261215.md",
    "P1_APPLICATION_BLOCKER_MATRIX_20261215.md",
    "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
)
ADD_FILES = {
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_sufficiency_research_v1.py": RUNTIME / "tests/integration/test_ir_sufficiency_research_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/build_ir_sufficiency_research_v1.py": RUNTIME / "tools/application_model/build_ir_sufficiency_research_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/finalize_ir_sufficiency_research_v1.py": RUNTIME / "tools/application_model/finalize_ir_sufficiency_research_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/package_ir_sufficiency_research_v1.py": RUNTIME / "tools/application_model/package_ir_sufficiency_research_v1.py",
    "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215_BASE.zip": BASE,
    "P1_CONSOLIDATION/07_VALIDATION/P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json": VALIDATION / "P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_APPLICATION_REVERSE_REPORT_20261215.md": VALIDATION / "P1_IR_SUFFICIENCY_APPLICATION_REVERSE_REPORT_20261215.md",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_CAMPAIGN_20261215.json": VALIDATION / "P1_IR_SUFFICIENCY_CAMPAIGN_20261215.json",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml": VALIDATION / "P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml",
    "P1_CONSOLIDATION/07_VALIDATION/CHECKPOINT_GLOBAL_PRE_IR_SUFFICIENCY_20261215.json": VALIDATION / "CHECKPOINT_GLOBAL_PRE_IR_SUFFICIENCY_20261215.json",
}
for path in RESEARCH.iterdir():
    if path.is_file():
        ADD_FILES[f"P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215/{path.name}"] = path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    if sha(BASE.read_bytes()) != BASE_SHA256:
        raise RuntimeError("BASE_PACK_HASH_MISMATCH")
    replacements = dict(REPLACE)
    additions = dict(ADD_FILES)
    for name in REPLACE_VALIDATION:
        replacements[f"P1_CONSOLIDATION/07_VALIDATION/{name}"] = VALIDATION / name
    junit_path = VALIDATION / "P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml"
    xml = ET.parse(junit_path).getroot()
    suites = [xml] if xml.tag == "testsuite" else list(xml.findall("testsuite"))
    summary = {k: sum(int(s.get(k, 0)) for s in suites) for k in ("tests", "failures", "errors", "skipped")}
    if summary != {"tests": 70, "failures": 0, "errors": 0, "skipped": 0}:
        raise RuntimeError(f"JUNIT_SUMMARY_MISMATCH:{summary}")
    with zipfile.ZipFile(BASE, "r") as source:
        if source.testzip() is not None:
            raise RuntimeError("BASE_ZIP_CRC_FAILURE")
        previous_manifest = source.read("MANIFEST.sha256")
        material = {item.filename: source.read(item.filename) for item in source.infolist()}
        for path, local in replacements.items():
            if not local.is_file():
                raise RuntimeError(f"REPLACEMENT_MISSING:{local}")
            material[path] = local.read_bytes()
        for path, local in additions.items():
            if not local.is_file():
                raise RuntimeError(f"ADDITION_MISSING:{local}")
            material[path] = local.read_bytes()
        material["P1_CONSOLIDATION/07_VALIDATION/MANIFEST_BASE_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215.sha256"] = previous_manifest
        material.pop("MANIFEST.sha256", None)
        # Build a complete unified diff against every path modified or added.
        diff_names = {**replacements, **additions}
        chunks = ["# Full source, contract, matrix and checkpoint delta against the audited base pack\n",
                  f"# base={BASE.name}\n# base_sha256={BASE_SHA256}\n"]
        for path, local in sorted(diff_names.items()):
            if path.endswith(".zip"):
                chunks.append(f"\n# Preserved complete nested base archive: {path}; SHA256={sha(local.read_bytes())}\n")
                continue
            old = source.read(path) if path in source.namelist() else b""
            new = local.read_bytes()
            try:
                old_text = old.decode("utf-8-sig").splitlines(keepends=True)
                new_text = new.decode("utf-8-sig").splitlines(keepends=True)
            except UnicodeDecodeError:
                chunks.append(f"\n# Binary addition/change: {path}; SHA256={sha(new)}; bytes={len(new)}\n")
                continue
            if old == new:
                continue
            chunks.append(f"\n# File: {path}\n")
            chunks.extend(difflib.unified_diff(old_text, new_text,
                         fromfile=f"base/{path}" if old else "/dev/null",
                         tofile=f"current/{path}", lineterm="\n"))
        diff_bytes = "".join(chunks).encode("utf-8")
        DIFF.write_bytes(diff_bytes)
        material[f"P1_CONSOLIDATION/07_VALIDATION/{DIFF.name}"] = diff_bytes
        manifest = "\n".join(f"{sha(data)}  {path}" for path, data in sorted(material.items())) + "\n"
        material["MANIFEST.sha256"] = manifest.encode("ascii")
        temporary = OUTPUT.with_suffix(".zip.tmp")
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as target:
            for path, data in sorted(material.items()):
                target.writestr(path, data)
        shutil.move(str(temporary), str(OUTPUT))
    DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT, DOWNLOADS)
    zip_hash = sha(OUTPUT.read_bytes())
    sidecar = f"{zip_hash}  {OUTPUT.name}\n"
    (VALIDATION / f"{OUTPUT.name}.sha256").write_text(sidecar, encoding="ascii")
    (DOWNLOADS.parent / f"{OUTPUT.name}.sha256").write_text(sidecar, encoding="ascii")
    with zipfile.ZipFile(OUTPUT, "r") as check:
        if check.testzip() is not None:
            raise RuntimeError("OUTPUT_CRC_FAILURE")
        names = check.namelist()
        bad = []
        for line in check.read("MANIFEST.sha256").decode("ascii").splitlines():
            expected, path = line.split("  ", 1)
            try:
                data = check.read(path)
            except KeyError:
                bad.append(f"MISSING:{path}")
                continue
            if sha(data) != expected:
                bad.append(f"SHA256:{path}")
        required = ["IR_EXPRESSIVITY_MATRIX.json", "IR_STRUCTURAL_GAPS.json",
                    "IR_MINIMAL_PRIMITIVES_CANDIDATES.json", "IR_COMPOSITION_RULES_CANDIDATES.json",
                    "IR_REVERSE_COUNTEREXAMPLES.json", "IR_NATIVE_TYPE_RESEARCH.json",
                    "IR_RELATION_MODEL_RESEARCH.json", "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json"]
        missing = [n for n in required if not any(path.endswith("/" + n) for path in names)]
        if bad or missing:
            raise RuntimeError(f"OUTPUT_MANIFEST_OR_REFERENCE_FAILURE:{bad}:{missing}")
    if sha(DOWNLOADS.read_bytes()) != zip_hash:
        raise RuntimeError("DOWNLOADS_COPY_HASH_MISMATCH")
    print(f"entries={len(names)} manifest_entries={len(names)-1} sha256={zip_hash} "
          f"output={OUTPUT} downloads={DOWNLOADS} junit={summary}")


if __name__ == "__main__":
    main()
