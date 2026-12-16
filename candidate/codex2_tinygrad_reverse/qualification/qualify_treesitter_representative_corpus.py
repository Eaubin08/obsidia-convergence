"""Exercise a broader set of catalogued native Tree-sitter grammars."""
from __future__ import annotations
import json, os, pathlib
import sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from obsidia_codex2.treesitter_language import analyze_tree_sitter
cache=str(pathlib.Path(os.environ.get("TEMP","."))/"obsidia-codex2-tree-sitter-cache")
fixtures={
 "javascript":"function add(a, b) { return a + b; }\n",
 "json":"{\"a\": [1, true, null]}\n",
 "html":"<main><p id=\"x\">hello</p></main>\n",
 "css":".panel { color: red; margin: 1px; }\n",
 "sql":"SELECT value FROM sample WHERE value > 0;\n",
 "bash":"value=1\nprintf '%s' \"$value\"\n",
 "yaml":"items:\n  - name: sample\n    enabled: true\n",
 "toml":"[sample]\nvalue = 1\n",
 "ruby":"def add(a, b)\n  a + b\nend\n",
 "php":"<?php function add($a, $b) { return $a + $b; } ?>",
 "swift":"func add(_ a: Int, _ b: Int) -> Int { return a + b }\n",
 "kotlin":"fun add(a: Int, b: Int): Int { return a + b }\n",
 "scala":"object Sample { def add(a: Int, b: Int): Int = a + b }\n",
}
records=[]
for language, source in fixtures.items():
    try:
        result=analyze_tree_sitter(source,language,source_ref=f"controlled:{language}",cache_dir=cache)
        records.append({"language":language,"status":"CST_EXPORTED","nodes":result["node_count"],"relations":result["relation_count"],"node_kinds":result["node_kinds"],"parse_has_error":result["parse_has_error"],"semantic_analysis":result["semantic_analysis"],"source_slices_included":result["source_slices_included"]})
    except Exception as exc:
        records.append({"language":language,"status":"UNAVAILABLE_OR_FAILED","error_code":str(exc)[:240]})
report={"schema":"OBSIDIA_TREE_SITTER_REPRESENTATIVE_CORPUS_V1","package":"tree-sitter-language-pack 2.2.0","catalogued_total":426,"previously_exercised":8,"new_profile_attempts":len(fixtures),"profiles":records,"successful_cst_profiles":sum(r["status"]=="CST_EXPORTED" and not r["parse_has_error"] for r in records),"claims":"CST only; no semantic/type/control-flow claim; catalog membership is not qualification"}
(ROOT/"reports/tree_sitter_representative_corpus.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps({"attempts":len(fixtures),"success":report["successful_cst_profiles"],"results":[(r["language"],r["status"],r.get("parse_has_error")) for r in records]},ensure_ascii=False))
