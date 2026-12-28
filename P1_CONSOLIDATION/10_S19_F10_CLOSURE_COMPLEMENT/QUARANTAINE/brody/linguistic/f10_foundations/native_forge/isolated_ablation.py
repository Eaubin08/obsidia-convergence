"""Bounded development ablation using native forge and four fresh interpreters."""
import json, subprocess, sys, os
from pathlib import Path
from . import construction as native
from . import combinatorial_construction as forge
from . import paired_differential as comparator

def run_isolated_ablation(*,family,seed,count=1,series=1,version="X39"):
    if type(count) is not int or not 1<=count<=32: return comparator._hold("COUNT_INVALID")
    if type(seed) is not int or type(series) is not int or series not in (1,2,3): return comparator._hold("INPUT_INVALID")
    generated=forge.native_cell_construction(family=family,language="fr",seed=seed,count=count,series=series,version=version)
    if generated.get("status")!="STRUCTURAL_RESULT_AVAILABLE": return comparator._hold("CONSTRUCTION_UNAVAILABLE")
    if generated.get("decision_authority")!="KX108_ONLY" or any(generated.get(k) is not False for k in ("verified_fact","memory_write","execution_authorized")): return comparator._hold("BOUNDARY_INVALID")
    payload=generated["result"]
    if native._digest(payload)!=generated["result_sha256"]: return comparator._hold("CONSTRUCTION_HASH_MISMATCH")
    rows=payload["cases"]
    if len(rows)!=count or any(r.get("language")!="fr" or r.get("family")!=family or r.get("series")!=series for r in rows): return comparator._hold("CASE_CONTRACT_INVALID")
    configs={}
    for label in ("BASE","A","B","AB"):
        try:
            run=subprocess.run([sys.executable,"-B","-m","brody.linguistic.f10_foundations.native_forge.x31_ablation_worker"],cwd=str(Path(__file__).resolve().parents[4]),input=json.dumps({"label":label,"rows":rows}),capture_output=True,text=True,encoding="utf-8",timeout=120,env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1"})
            if run.returncode: return comparator._hold("WORKER_FAILED:"+label+":"+run.stderr[-800:])
            configs[label]=json.loads(run.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired) as e: return comparator._hold("WORKER_UNRESOLVED:"+label+":"+type(e).__name__)
    comparison=comparator.compare_paired_configurations(configurations=configs)
    if comparison.get("status")!="STRUCTURAL_RESULT_AVAILABLE": return comparison
    return native._envelope("NATIVE_X31_ISOLATED_ABLATION",{"comparison":comparison,"configuration_observations":configs,"historical_exam_equivalence":False,"current_runtime_globals_used":True,"full_historical_configuration_reproduced":False,"causal_attribution_proven":False,"method_promotion":False})
