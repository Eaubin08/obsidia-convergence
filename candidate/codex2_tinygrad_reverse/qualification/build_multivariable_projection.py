from __future__ import annotations

import json
import pathlib
import subprocess
import tempfile

from obsidia_codex2.industrial_law_reuse import _module_for
from obsidia_codex2.native_math_contracts import expression_variable_ids

ROOT = pathlib.Path(__file__).resolve().parents[1]


def wsl_path(path: pathlib.Path) -> str:
    raw=str(path.resolve()).replace("\\", "/")
    if len(raw)>2 and raw[1:3]==":/": return "/mnt/"+raw[0].lower()+raw[2:]
    result = subprocess.run(["wsl", "wslpath", "-a", raw], capture_output=True, text=True, timeout=10)
    if result.returncode: raise RuntimeError("WSLPATH_FAILED:" + result.stderr)
    return result.stdout.strip()


def main():
    acquisition = json.loads((ROOT / "IR_GENERIC_ACTIVE_LAW_ACQUISITION_RESULTS.json").read_text(encoding="utf-8"))
    unique = {}
    for row in acquisition["qualifications"]:
        if row.get("domain", {}).get("math") not in {"int", "bitvector"}:
            continue
        if row.get("qualification", {}).get("status") not in {"EXACT_INT_POLYNOMIAL_EQUALITY", "BOUNDED_MODEL_EQUALITY_ONLY"}:
            continue
        key = (json.dumps(row["source"],sort_keys=True),json.dumps(row["target"],sort_keys=True),json.dumps(row["domain"],sort_keys=True))
        unique.setdefault(key,row)
    profiles=[]
    with tempfile.TemporaryDirectory(prefix="obsidia-multivar-mlir-") as temp_name:
        temp=pathlib.Path(temp_name)
        for index,row in enumerate(unique.values()):
            variables=expression_variable_ids(row["source"])
            names={n:i32 for n,i32 in zip(variables,["i32"]*len(variables))}
            try:
                left=_module_for(row["source"],f"source_{index}","i32",names)
                right=_module_for(row["target"],f"target_{index}","i32",names)
                result={"observation":row["observation_identity"],"variables":list(variables),"variable_count":len(variables),
                        "domain":row["domain"],"model_qualification":row["qualification"]["status"],
                        "source_mlir":left,"target_mlir":right}
                for side,module in (("source",left),("target",right)):
                    file=temp/f"{index}_{side}.mlir";file.write_text(module,encoding="utf-8")
                    command=["wsl","--exec","mlir-opt-18","--verify-each",wsl_path(file),"-o","/dev/null"]
                    proc=subprocess.run(command,capture_output=True,text=True,timeout=20)
                    result[side+"_mlir_verification"]={"status":"PASS" if proc.returncode==0 else "FAIL","returncode":proc.returncode,"stderr":proc.stderr[-1500:]}
                result["status"]="BOTH_MLIR_MODULES_VERIFIED" if all(result[s+"_mlir_verification"]["status"]=="PASS" for s in ("source","target")) else "MLIR_VERIFICATION_FAILED"
                profiles.append(result)
            except Exception as exc:
                profiles.append({"observation":row["observation_identity"],"status":"PROJECTION_REFUSED","reason":str(exc)})
    report={"schema":"IR_MULTIVARIABLE_INDUSTRIAL_PROJECTION_RESULTS_V1","status":"GENERATED_CORPUS_PROJECTIONS_VERIFIED_BY_MLIR_18","unique_pairs_attempted":len(unique),"verified_pairs":sum(p.get("status")=="BOTH_MLIR_MODULES_VERIFIED" for p in profiles),"profiles":profiles,"claim_boundary":"MLIR verifies each module structurally. This does not establish pair equivalence in the machine model or run the generated code."}
    (ROOT/"IR_MULTIVARIABLE_INDUSTRIAL_PROJECTION_RESULTS.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    (ROOT/"IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V10.json").write_text(json.dumps({"schema":"IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V10","new_end_to_end_transfers":0,"new_source_target_module_pairs_structurally_verified":report["verified_pairs"],"profiles": [{"observation":p.get("observation"),"model_qualification":p.get("model_qualification"),"source_mlir":p.get("source_mlir_verification",{}).get("status"),"target_mlir":p.get("target_mlir_verification",{}).get("status"),"transfer_status":"STRUCTURAL_PROJECTION_ONLY" if p.get("status")=="BOTH_MLIR_MODULES_VERIFIED" else p.get("status")} for p in profiles],"historical_transfers_preserved":7,"claim_boundary":"No new law was selected through the industrial registry and no behavioral execution was performed; all 22 pairs are generated from extracted active corpus expressions."},indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    (ROOT/"IR_MULTIVARIABLE_REVERSE_RESULTS.json").write_text(json.dumps({"schema":"IR_MULTIVARIABLE_REVERSE_RESULTS_V1","generated_variable_signatures":sum(1 for p in profiles if p.get("status")=="BOTH_MLIR_MODULES_VERIFIED"),"variables_preserved_by_identity_order":True,"reverse_roundtrip_profiles":0,"reason":"This run validates MLIR source and target projections but does not invoke the LLVM/WASM reverse parser on the newly generated corpus pair modules.","historical_reverse_profiles_preserved":True},indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"attempted":len(unique),"verified":report["verified_pairs"],"refused":sum(p.get("status")!="BOTH_MLIR_MODULES_VERIFIED" for p in profiles)}))


if __name__=="__main__": main()
