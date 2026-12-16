from __future__ import annotations
import json, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tinygrad.dtype import dtypes
from tinygrad.uop.ops import Ops, PatternMatcher, UPat, UOp
from obsidia_codex2.tinygrad_codegen import trace_tinygrad_pattern_rewrite
def fold(x,y): return UOp.const(x.arg+y.arg,dtype=x.dtype)
a,b=UOp(Ops.CONST,dtype=dtypes.int,arg=2),UOp(Ops.CONST,dtype=dtypes.int,arg=3)
root=UOp(Ops.ADD,dtype=dtypes.int,src=(a,b))
matcher=PatternMatcher([(UPat(Ops.ADD,src=(UPat(Ops.CONST,name="x"),UPat(Ops.CONST,name="y"))),fold)])
result=trace_tinygrad_pattern_rewrite(root,matcher,name="fixture-add-constant-fold",source_ref="fixture:tinygrad-native-pattern-rewrite")
out=ROOT/"reports"/"tinygrad_native_rewrite_trace_20261215.json"
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(out)
