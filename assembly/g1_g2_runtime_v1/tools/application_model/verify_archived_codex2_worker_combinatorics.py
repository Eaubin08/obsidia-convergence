"""Run the verified archived Codex2 schema worker in a disposable temporary directory."""
import hashlib,json,subprocess,sys,tempfile,zipfile
from pathlib import Path
repo=Path(__file__).resolve().parents[4]
campaign=repo/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
archive=next(Path("C:/Users/User/Downloads").glob("*CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip"))
with zipfile.ZipFile(archive) as z:
    member=next(n for n in z.namelist() if n.endswith("obsidia_codex2/codex1_schema_worker.py"))
    worker=z.read(member)
worker_sha=hashlib.sha256(worker).hexdigest()
source=repo/"assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py"
source_bytes=source.read_bytes(); source_sha=hashlib.sha256(source_bytes).hexdigest()
schema={"type":"object","properties":{"native_operation":{"type":"string","enum":["ADD","SUB"]},
 "native_dtype":{"type":"string","enum":["int32","float32"]},"source_arity":{"type":"integer","minimum":2,"maximum":2}},
 "required":["native_operation","native_dtype","source_arity"],"additionalProperties":False}
with tempfile.TemporaryDirectory(prefix="obsidia_codex2_worker_readonly_") as td:
    root=Path(td); wp=root/"codex1_schema_worker.py"; sp=root/"active_schema_grammar_acquisition_v1.py"
    wp.write_bytes(worker); sp.write_bytes(source_bytes)
    proc=subprocess.Popen([sys.executable,str(wp),str(sp),source_sha],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8")
    ready=json.loads(proc.stdout.readline()); replies=[]
    if ready.get("status")!="READY" or ready.get("source_sha256")!=source_sha:
        proc.kill(); raise RuntimeError("ARCHIVED_CODEX2_WORKER_NOT_READY:"+repr(ready))
    for index in range(4):
        proc.stdin.write(json.dumps({"schema":schema,"candidate_index":index},separators=(",",":"))+"\n");proc.stdin.flush()
        replies.append(json.loads(proc.stdout.readline()))
    proc.stdin.write('{"shutdown":true}\n');proc.stdin.flush(); proc.wait(timeout=10)
    stderr=proc.stderr.read()
    if proc.returncode!=0: raise RuntimeError("ARCHIVED_WORKER_EXIT:"+str(proc.returncode)+":"+stderr)
unique={json.dumps(r["witness"],sort_keys=True,separators=(",",":")) for r in replies if r.get("status")=="VALID"}
report={"worker_member":member,"worker_sha256":worker_sha,"current_codex1_schema_source_sha256":source_sha,
 "worker_runtime_python":ready.get("python"),"worker_jsonschema_version":ready.get("jsonschema"),"worker_lxml_version":ready.get("lxml"),
 "candidate_indices":[r.get("witness") for r in replies],"candidate_statuses":[r.get("status") for r in replies],
 "domain_cardinality":4,"archived_worker_distinct_witnesses":len(unique),"archived_worker_missing_combinations":4-len(unique),
 "worker_subprocess_exit":proc.returncode,"worker_stderr":stderr,"extraction":"temporary directory removed after run",
 "codex2_archive_modified":False,"codex2_worktree_modified":False,
 "qualification":"Archived schema worker actually executed against a bounded 2x2 JSON Schema domain; this does not execute Tinygrad UPat or prove its admissible operation domain."}
path=campaign/"IR_CODEX2_ARCHIVED_WORKER_COMBINATORICS_20261216.json"
path.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
shared_path=campaign/"IR_SHARED_NON_SINGLETON_GENERATION_RESULTS_20261216.json"
shared=json.loads(shared_path.read_text(encoding="utf-8"));shared["mixed_radix_control"]["archived_worker_execution"]=report
shared_path.write_text(json.dumps(shared,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"archived_worker_unique":len(unique),"domain_cardinality":4,"report":str(path)}))
