"""Run the candidate suite and emit a small JUnit XML report."""
from __future__ import annotations

import pathlib
import sys
import time
import unittest
import xml.etree.ElementTree as ET


ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))


class RecordingResult(unittest.TextTestResult):
    """Keep every testcase outcome so JUnit is a replayable result ledger."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.outcomes.append((test, "passed", ""))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcomes.append((test, "failure", self.failures[-1][1]))

    def addError(self, test, err):
        super().addError(test, err)
        self.outcomes.append((test, "error", self.errors[-1][1]))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.outcomes.append((test, "skipped", reason))

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.outcomes.append((test, "expected_failure", self.expectedFailures[-1][1]))

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.outcomes.append((test, "unexpected_success", "unexpected success"))


runner = unittest.TextTestRunner(verbosity=2, resultclass=RecordingResult)
started = time.time()
result = runner.run(suite)
suite_count = result.testsRun
failures = result.failures
errors = result.errors
root = ET.Element("testsuites")
ts = ET.SubElement(root, "testsuite", {
    "name": "codex2.tinygrad.reverse",
    "tests": str(suite_count),
    "failures": str(len(failures)),
    "errors": str(len(errors)),
    "skipped": str(len(result.skipped)),
    "time": f"{time.time() - started:.6f}",
})
for test, status, detail in result.outcomes:
    case = ET.SubElement(ts, "testcase", {
        "classname": test.__class__.__name__, "name": test._testMethodName,
    })
    if status == "failure":
        failure = ET.SubElement(case, "failure", {"message": detail[-500:]})
        failure.text = detail
    elif status == "error":
        error = ET.SubElement(case, "error", {"message": detail[-500:]})
        error.text = detail
    elif status == "skipped":
        ET.SubElement(case, "skipped", {"message": detail})
    elif status == "unexpected_success":
        ET.SubElement(case, "failure", {"message": detail})
path = ROOT / "reports" / "codex2_tinygrad_reverse.junit.xml"
ET.indent(root, space="  ")
ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
print(f"JUnit: {path}")
raise SystemExit(0 if result.wasSuccessful() else 1)
