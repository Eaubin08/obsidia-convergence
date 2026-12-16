import difflib,json
from pathlib import Path
repo=Path(__file__).resolve().parents[4]
campaign=repo/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
scope=json.loads((campaign/"CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json").read_text(encoding="utf-8"))
paths=[x["path"] for x in scope["files"] if isinstance(x,dict) and x.get("session_start_status")=="NEW_THIS_CAMPAIGN"]
chunks=[]
for rel in paths:
    text=(repo/rel).read_text(encoding="utf-8-sig").splitlines(keepends=True)
    chunks.append(f"diff --git a/{rel} b/{rel}\nnew file mode 100644\n")
    chunks.extend(difflib.unified_diff([],text,fromfile="/dev/null",tofile=f"b/{rel}",n=3))
target=campaign/"CAMPAIGN_NEW_SOURCE_ADDITIONS.patch"
target.write_text("".join(chunks),encoding="utf-8",newline="")
print(json.dumps({"new_files":len(paths),"patch":str(target),"bytes":target.stat().st_size}))
