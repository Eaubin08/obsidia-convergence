from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[3]
BASELINE = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip"
EXPECTED = "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"
NESTED = "references/P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip"
JUNIT = "campaign/P1_STRUCTURAL_LEARNING_CONSOLIDATED_JUNIT_20261215.xml"


def main() -> int:
    raw = BASELINE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED:
        raise SystemExit("HISTORICAL_BASELINE_SHA256_MISMATCH")
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        if outer.testzip() is not None:
            raise SystemExit("OUTER_CRC_FAILURE")
        with zipfile.ZipFile(io.BytesIO(outer.read(NESTED))) as historical:
            if historical.testzip() is not None:
                raise SystemExit("NESTED_CRC_FAILURE")
            root = ET.fromstring(historical.read(JUNIT))
    cases = root.findall(".//testcase")
    if len(cases) != 208:
        raise SystemExit(f"HISTORICAL_CASE_COUNT_MISMATCH:{len(cases)}")
    nodeids = []
    for case in cases:
        module = case.attrib["classname"].split(".")[-1]
        nodeids.append(str(ROOT / "assembly" / "g1_g2_runtime_v1" / "tests" / "integration" /
                           (module + ".py")) + "::" + case.attrib["name"])
    out = Path(__file__).resolve().parent
    all_cases = []
    logs = []
    codes = []
    for batch_no, offset in enumerate(range(0, len(nodeids), 20), start=1):
        batch_xml = out / f"HISTORICAL_208_BATCH_{batch_no:02d}_JUNIT.xml"
        command = [sys.executable, "-m", "pytest", "-q", "--junitxml=" + str(batch_xml),
                   *nodeids[offset:offset + 20]]
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        codes.append(completed.returncode)
        logs.append(f"BATCH {batch_no} exit={completed.returncode}\n{completed.stdout}{completed.stderr}")
        if not batch_xml.exists():
            raise SystemExit(f"BATCH_JUNIT_MISSING:{batch_no}")
        parsed = ET.parse(batch_xml).getroot()
        all_cases.extend(parsed.findall(".//testcase"))
    consolidated = ET.Element("testsuite", name="historical_208_exact_nodeids",
        tests=str(len(all_cases)), failures=str(sum(case.find("failure") is not None for case in all_cases)),
        errors=str(sum(case.find("error") is not None for case in all_cases)),
        skipped=str(sum(case.find("skipped") is not None for case in all_cases)))
    for case in all_cases:
        consolidated.append(case)
    ET.ElementTree(consolidated).write(out / "HISTORICAL_208_REGRESSION_JUNIT.xml",
                                       encoding="utf-8", xml_declaration=True)
    (out / "HISTORICAL_208_REGRESSION_CONSOLE.log").write_text("\n".join(logs), encoding="utf-8")
    report = {"baseline_archive_sha256": digest, "baseline_junit": JUNIT,
              "historical_nodeids_selected": len(nodeids), "cases_replayed": len(all_cases),
              "failures": int(consolidated.attrib["failures"]), "errors": int(consolidated.attrib["errors"]),
              "skipped": int(consolidated.attrib["skipped"]), "batch_exit_codes": codes,
              "scope": "exact historical 208 nodeids, not combined with newer targeted tests"}
    (out / "HISTORICAL_208_REGRESSION_RESULT.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
