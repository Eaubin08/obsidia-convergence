"""Read-only native interface inventory; no runtime mutation."""
import ast, hashlib, json, subprocess, sys
from pathlib import Path
D=Path.home()/"Downloads"
R=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"
T=R/"assembly/g1_g2_runtime_v1"
S=D/"P1_GITHUB_SYNC"
def git(*a):
    return subprocess.check_output(["git","-C",str(S),*a],text=True).strip()
assert git("branch","--show-current")=="p1-integration-sync"
assert not git("status","--porcelain")
git("pull","--ff-only","origin","p1-integration-sync")
files=[]
for p in T.glob("obsidia_p1_*.py"):
    files.append(p)
for p in (T/"p1_heritage_integration").rglob("*.py"):
    if "historical" not in p.parts or p.name in ("lot05_chantiers.py","lot06_persistance.py","referentiel.py"):
        files.append(p)
out=[]
for p in sorted(set(files)):
    b=p.read_bytes()
    row={"path":p.relative_to(T).as_posix(),"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}
    try:
        tree=ast.parse(b)
        row["interfaces"]=[{"name":n.name,"args":ast.unparse(n.args),"line":n.lineno} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    except SyntaxError as e:
        row["parse_error"]=str(e)
    out.append(row)
dest=S/"P1_SYNC"/"CHECKPOINTS"/"NATIVE04_INTERFACES.json"
dest.parent.mkdir(parents=True,exist_ok=True)
dest.write_text(json.dumps({"files":out,"release":"HOLD"},indent=2,ensure_ascii=True),encoding="utf-8")
git("add","--",str(dest.relative_to(S)))
print(git("diff","--cached","--stat"))
print("INTERFACES_PREPARED",len(out))
print("REVIEW_BEFORE_PUBLIC_PUSH")
