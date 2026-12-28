"""Read-only Java 17 javac Tree API adapter; target classes are never emitted."""
from __future__ import annotations
import json, pathlib, shutil, subprocess, tempfile
from typing import Any
ROOT=pathlib.Path(__file__).resolve().parents[1]
HELPER=ROOT/"languages"/"java_nativetrees"/"JavaSemanticExport.java"
class JavaAnalysisError(ValueError): pass
def analyze_java_source(source:str,*,include_identifiers:bool=False)->dict[str,Any]:
    if type(source) is not str or len(source.encode("utf-8"))>2_000_000: raise JavaAnalysisError("JAVA_SOURCE_INVALID_OR_TOO_LARGE")
    java=shutil.which("java")
    if not java or not HELPER.is_file(): raise JavaAnalysisError("JDK_OR_HELPER_UNAVAILABLE")
    with tempfile.TemporaryDirectory(prefix="obsidia-java-ir-") as temp:
        target=pathlib.Path(temp)/"Candidate.java";target.write_text(source,encoding="utf-8")
        run=subprocess.run([java,str(HELPER),str(target),str(include_identifiers).lower()],capture_output=True,text=True,encoding="utf-8",timeout=60)
        if run.returncode: raise JavaAnalysisError("JAVAC_TREE_EXPORT_FAILED:"+run.stderr[-1000:])
        try: result=json.loads(run.stdout)
        except json.JSONDecodeError as exc: raise JavaAnalysisError("JAVAC_TREE_EXPORT_JSON_INVALID") from exc
    if result.get("schema")!="OBSIDIA_JAVAC_TREE_API_CANDIDATE_V1" or result.get("target_code_executed") is not False:
        raise JavaAnalysisError("JAVAC_TREE_EXPORT_CONTRACT_INVALID")
    result["identifiers_redacted_by_default"]=not include_identifiers
    result["semantic_equivalence"]="NOT_CLAIMED"
    return result
__all__=["JavaAnalysisError","analyze_java_source"]
