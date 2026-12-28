"""X21 group metrics: X20 F-beta engine plus explicit composition depth."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
from . import x20_metrics as x20
# Existing native X20 metrics engine.


def evaluate(source: dict) -> dict:
    out=x20.evaluate(source)
    depth_groups={}
    for depth in (2,3,4):
        cells=[c for c in source["cells"].values() if c["family"]==f"cross_depth_{depth}"]
        if cells:
            depth_groups[f"depth_{depth}"]=x20._aggregate(cells,sum(c["cases"] for c in cells),len(cells))
    out["by"]["combination_depth"]=depth_groups
    out["combination_coverage"]={
        "existing_depth_groups":sorted(depth_groups),
        "cells_per_depth":{k:v["total_cases"] for k,v in depth_groups.items()},
        "depth_coverage":"depth 2, 3 and 4+ are generated; deeper >6 clauses are not covered",
    }
    return out


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("input",type=Path); ap.add_argument("output",type=Path); a=ap.parse_args()
    result=evaluate(json.loads(a.input.read_text(encoding="utf-8")))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=True,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(json.dumps({"split":result["source_split"],"cases":result["overall"]["total_cases"],
                      "micro":result["overall"]["micro"],
                      "depths":{k:v["micro"] for k,v in result["by"]["combination_depth"].items()}}))


if __name__=="__main__":main()
