"""X20 metrics over frozen X19 relation TP/FP/FN aggregates.

No parser or oracle is called here. Missing/held oracle mass is always reported
as coverage and is never silently treated as a successful or failed case.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Iterable


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    fs = {}
    # F0 is the beta->0 limit (precision); explicitly distinguish it from
    # relation exactness, which is reported separately below.
    fs["F0"] = p
    for beta in (0.5, 1, 2, 3):
        b2 = beta * beta
        den = (1 + b2) * tp + b2 * fn + fp
        fs[f"F{beta:g}"] = (1 + b2) * tp / den if den else None
    denom = tp + fp + fn
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": p, "recall": r,
        "f_beta": fs,
        "relation_exactness_jaccard": tp / denom if denom else None,
        "false_attachment_rate": fp / (tp + fp) if tp + fp else None,
        "missing_relation_rate": fn / (tp + fn) if tp + fn else None,
        "scored_gold_relations": tp + fn,
        "scored_predicted_relations": tp + fp,
    }


def _aggregate(cells: Iterable[dict], total_cases: int, total_cells: int) -> dict:
    cells = list(cells)
    tp = sum(c["relation"]["tp"] for c in cells)
    fp = sum(c["relation"]["fp"] for c in cells)
    fn = sum(c["relation"]["fn"] for c in cells)
    scored_cases = sum(c["relation_cases"] for c in cells)
    strict = defaultdict(int)
    for c in cells:
        for status, count in c["certification"].items():
            strict[status] += count
    scored = [c for c in cells if c["relation_cases"] > 0]
    macro_metrics = [_prf(c["relation"]["tp"], c["relation"]["fp"], c["relation"]["fn"]) for c in scored]
    macro = {}
    for name in ("precision", "recall", "F0", "F0.5", "F1", "F2", "F3", "relation_exactness_jaccard", "false_attachment_rate", "missing_relation_rate"):
        vals = []
        for m in macro_metrics:
            v = m["f_beta"].get(name) if name.startswith("F") else m.get(name)
            if v is not None:
                vals.append(v)
        macro[name] = sum(vals) / len(vals) if vals else None
    out = _prf(tp, fp, fn)
    strict_total = sum(strict.values())
    structure_contract_available = (
        bool(cells) and all(c["family"] == "subject_predicate" for c in cells)
    )
    strict_resolved = strict.get("PASS", 0) + strict.get("PARTIAL", 0) + strict.get("FAIL", 0)
    out.update({
        "micro": out.copy(),
        "macro_over_scored_cells": macro,
        "case_coverage": scored_cases / total_cases if total_cases else None,
        "oracle_cell_coverage": len(scored) / total_cells if total_cells else None,
        "scored_cases": scored_cases,
        "total_cases": total_cases,
        "scored_cells": len(scored),
        "total_cells": total_cells,
        "unscored_or_hold_cases": total_cases - scored_cases,
        "strict_case_status": dict(strict),
        "strict_status_denominator": total_cases,
        "strict_status_rates": {s: strict.get(s, 0) / total_cases if total_cases else None for s in ("PASS", "PARTIAL", "FAIL", "HOLD")},
        "complete_structure_exactness": (
            strict.get("PASS", 0) / strict_resolved
            if structure_contract_available and strict_resolved else None
        ),
        "complete_structure_exactness_status": (
            "SCORABLE_SUBJECT_PREDICATE_CONTRACT_ONLY"
            if structure_contract_available else "HOLD_NO_COMPLETE_FAMILY_ORACLE"
        ),
        "complete_structure_coverage": strict_resolved / total_cases if structure_contract_available and total_cases else None,
        "macro_denominator": "scored cells only; coverage and HOLD counts are reported separately",
    })
    return out


def evaluate(x19: dict) -> dict:
    cells = list(x19["cells"].values())
    total_cases = sum(c["cases"] for c in cells)
    # Group identities are sourced from the frozen cell keys, never inferred
    # from model output. `mechanism` dimensions lack TP/FP/FN and stay HOLD.
    groups = {"family": defaultdict(list), "language": defaultdict(list), "series": defaultdict(list), "combination": defaultdict(list)}
    for c in cells:
        groups["family"][c["family"]].append(c)
        groups["language"][c["language"]].append(c)
        groups["series"][f"S{c['series']}"] .append(c)
        if c["family"] == "cross_composition":
            groups["combination"][f"{c['language']}/S{c['series']}"] .append(c)
    out = {
        "schema": "F10_X20_METRICS_V1",
        "source_split": x19["split"],
        "source_dataset_sha256": x19["dataset_sha256"],
        "source_parser_sha256": x19["parser_sha256"],
        "metric_basis": "frozen X19 TP/FP/FN relation aggregates; no rerun",
        "beta_definition": "F0 is precision (beta→0 limit); F0.5, F1, F2, F3 use count-based F-beta formula",
        "overall": _aggregate(cells, total_cases, len(cells)),
        "by": {},
        "dimension_status": {},
        "certification_note": "Relation counts are diagnostic where family oracle is not SCORABLE. No relation metric upgrades a HOLD family to PASS.",
    }
    for axis, mapping in groups.items():
        out["by"][axis] = {}
        for key, subset in sorted(mapping.items()):
            out["by"][axis][key] = _aggregate(subset, sum(c["cases"] for c in subset), len(subset))
    # X19 stores accuracy counts for dimensions but not dimension TP/FP/FN.
    # We expose accuracy and label F-beta as unavailable rather than inventing
    # a binary confusion matrix or using accuracy as recall/precision.
    for name, d in x19.get("dimensions", {}).items():
        by_cell = {}
        for cell_key, value in d.get("cells", {}).items():
            by_cell[cell_key] = {
                "correct": value["correct"], "evaluated": value["evaluated"],
                "accuracy": value["correct"] / value["evaluated"] if value["evaluated"] else None,
                "f_beta": {k: None for k in ("F0", "F0.5", "F1", "F2", "F3")},
                "status": "DIAGNOSTIC_ONLY_NO_TP_FP_FN",
            }
        out["dimension_status"][name] = {
            "correct": d["correct"], "evaluated": d["evaluated"],
            "accuracy": d["accuracy"], "f_beta": {k: None for k in ("F0", "F0.5", "F1", "F2", "F3")},
            "status": "DIAGNOSTIC_ONLY_NO_TP_FP_FN",
            "by_cell": by_cell,
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    result = evaluate(json.loads(args.input.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"source": result["source_split"], "micro": result["overall"]["micro"], "coverage": result["overall"]["case_coverage"], "hold": result["overall"]["strict_case_status"].get("HOLD", 0)}))


if __name__ == "__main__":
    main()
