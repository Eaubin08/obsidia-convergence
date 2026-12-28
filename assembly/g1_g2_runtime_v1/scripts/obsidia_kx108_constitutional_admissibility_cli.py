"""Local standalone runner for the non-authorizing KX108 input contract."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts import obsidia_kx108_constitutional_input_contract_candidate_v1 as contract


def _read(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_new(path: str, value: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    evaluate = sub.add_parser("evaluate", help="verify native evidence without invoking KX108")
    evaluate.add_argument("input")
    evaluate.add_argument("--output", required=True, help="new JSON result path; existing files are never overwritten")
    evaluate.add_argument("--journal", help="optional local append-only hash-chain journal")
    verify = sub.add_parser("verify-result", help="verify result integrity and non-authorizing boundary")
    verify.add_argument("result")
    journal = sub.add_parser("verify-journal", help="verify a local journal hash chain")
    journal.add_argument("path")
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        result = contract.evaluate_constitutional_admissibility(_read(args.input))
        _write_new(args.output, result)
        journal_status = None
        if args.journal:
            journal_status = contract.append_evaluation_journal(args.journal, result)
        print(json.dumps({"status": result.get("status"),
            "evaluation_sha256": result.get("evaluation_sha256"),
            "execution_authorized": False, "consumed_by_kx108": False,
            "journal": journal_status}, sort_keys=True))
        return 0
    if args.command == "verify-result":
        result = contract.verify_standalone_result(_read(args.result))
    else:
        result = contract.verify_evaluation_journal(args.path)
    print(json.dumps(result, sort_keys=True))
    return 0 if result.get("status") in {
        "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING", "JOURNAL_CHAIN_VALID_LOCAL_ONLY"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
