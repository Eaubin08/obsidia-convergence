import ast,hashlib,json,subprocess,shutil,tempfile,sys
from pathlib import Path
D=Path.home()/"Downloads"
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
report={"release":"HOLD","status":"BLOCKED","relations":[]}
def git(*a):
    return subprocess.check_output(["git",*map(str,a)],text=True).strip()
def sha(b): return hashlib.sha256(b).hexdigest()
def norm(b): return b.decode("utf-8-sig").replace("\r\n","\n").encode()
def funcs(b):
    tree=ast.parse(b)
    return {n.name:sha(ast.dump(n,include_attributes=False).encode()) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef))}
try:
    assert shutil.disk_usage(D).free>4*1024**3,"DISK_RESERVE"
    with tempfile.TemporaryDirectory(prefix="P1_TOOLING_",dir=D) as tmp:
        remote="https://github.com/Eaubin08/obsidia-tooling.git"
        git("clone","--depth","1","--single-branch","--branch","integration/harness-lots01-14",remote,tmp)
        root=Path(tmp)
        report["tooling_head"]=git("-C",root,"rev-parse","HEAD")
        h=root/"obsidia_tooling/harness"
        local=T/"p1_heritage_integration/historical"
        for p in sorted((h/"legacy").rglob("*")):
            if not p.is_file() or p.suffix not in (".py",".json",".csv",".md"): continue
            rel=p.relative_to(h/"legacy")
            q=local/rel
            a=p.read_bytes()
            row={"path":rel.as_posix(),"tooling_sha256":sha(a)}
            if not q.is_file(): row["relation"]="ABSENT_AT_SAME_PATH"
            else:
                b=q.read_bytes()
                row["p1_sha256"]=sha(b)
                row["relation"]="IDENTICAL" if a==b else "NORMALIZED_IDENTICAL" if norm(a)==norm(b) else "DIVERGENT"
                if p.suffix==".py" and row["relation"]=="DIVERGENT":
                    x,y=funcs(a),funcs(b)
                    row["same_top_level"]=sorted(k for k in x.keys()&y.keys() if x[k]==y[k])
                    row["changed_top_level"]=sorted(k for k in x.keys()&y.keys() if x[k]!=y[k])
                    row["tooling_only"]=sorted(x.keys()-y.keys())
                    row["p1_only"]=sorted(y.keys()-x.keys())
            report["relations"].append(row)
        report["harness_interfaces"]=[]
        for p in sorted(h.rglob("*.py")):
            if "legacy" in p.parts: continue
            b=p.read_bytes()
            tree=ast.parse(b)
            report["harness_interfaces"].append({"path":p.relative_to(h).as_posix(),"sha256":sha(b),"functions":[{"name":n.name,"args":ast.unparse(n.args)} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]})
        from collections import Counter
        report["counts"]=dict(Counter(x["relation"] for x in report["relations"]))
        report["status"]="PASS_INVENTORY_ONLY"
except Exception as exc:
    report["error_type"]=type(exc).__name__
finally:
    p=S/"REPORTS/NATIVE06.json"
    p.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("relations","harness_interfaces")}))
sys.exit(0 if report["status"]=="PASS_INVENTORY_ONLY" else 1)
