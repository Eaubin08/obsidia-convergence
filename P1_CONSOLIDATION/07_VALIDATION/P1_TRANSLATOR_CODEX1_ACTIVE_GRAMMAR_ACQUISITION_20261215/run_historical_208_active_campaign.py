from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[3]
BASELINE = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip"
EXPECTED = "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2"
JUNIT = "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml"


def main() -> int:
    raw = BASELINE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED:
        raise SystemExit("HISTORICAL_BASELINE_SHA256_MISMATCH")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise SystemExit("BASELINE_CRC_FAILURE")
        root = ET.fromstring(archive.read(JUNIT))
    historical = root.findall(".//testcase")
    if len(historical) != 208:
        raise SystemExit(f"BASELINE_SELECTOR_COUNT_MISMATCH:{len(historical)}")
    nodeids = []
    for case in historical:
        module = case.attrib["classname"].split(".")[-1]
        nodeids.append(str(ROOT / "assembly" / "g1_g2_runtime_v1" / "tests" / "integration" /
                           (module + ".py")) + "::" + case.attrib["name"])

    output = Path(__file__).resolve().parent
    all_cases = []
    logs = []
    exit_codes = []
    for batch_no, offset in enumerate(range(0, len(nodeids), 20), start=1):
        junit = output / f"HISTORICAL_208_BATCH_{batch_no:02d}_JUNIT.xml"
        command = [sys.executable, "-m", "pytest", "-q", "--junitxml=" + str(junit),
                   *nodeids[offset:offset + 20]]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        exit_codes.append(result.returncode)
        logs.append(f"BATCH {batch_no} exit={result.returncode}\n{result.stdout}{result.stderr}")
        if not junit.exists():
            raise SystemExit(f"JUNIT_MISSING:{batch_no}")
        all_cases.extend(ET.parse(junit).getroot().findall(".//testcase"))

    failures = sum(case.find("failure") is not None for case in all_cases)
    errors = sum(case.find("error") is not None for case in all_cases)
    skipped = sum(case.find("skipped") is not None for case in all_cases)
    combined = ET.Element("testsuite", name="historical_208_exact_nodeids",
                          tests=str(len(all_cases)), failures=str(failures), errors=str(errors), skipped=str(skipped))
    for case in all_cases:
        combined.append(case)
    ET.ElementTree(combined).write(output / "HISTORICAL_208_REGRESSION_JUNIT.xml",
                                   encoding="utf-8", xml_declaration=True)
    (output / "HISTORICAL_208_REGRESSION_CONSOLE.log").write_text("\n".join(logs), encoding="utf-8")
    report = {"baseline_archive_sha256": digest, "baseline_junit": JUNIT,
              "historical_nodeids_selected": len(nodeids), "cases_replayed": len(all_cases),
              "failures": failures, "errors": errors, "skipped": skipped,
              "batch_exit_codes": exit_codes,
              "scope": "exact historical 208 nodeids; new targeted suite is reported separately"}
    (output / "HISTORICAL_208_REGRESSION_RESULT.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return int(any(exit_codes))


if __name__ == "__main__":
    raise SystemExit(main())
