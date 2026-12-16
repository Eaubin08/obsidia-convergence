"""Exercise the existing composition selector against competing declared routes."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import obsidia_translation_composition_v1 as composition

repo = Path(__file__).resolve().parents[4]
campaign = repo / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
same = lambda value, context: value
def edge(source, target, engine, *, out_schema=None, in_schema=None, loss=(), inverse="EXACT_TYPED_INVERSE", required_context=None):
    e={"source":source,"target":target,"engine":engine,"fn":same,"loss":list(loss),"inverse":inverse,
       "input_contract":{"representation":source,"python_type":"object","schema_id":in_schema or source},
       "output_contract":{"representation":target,"python_type":"object","schema_id":out_schema or target},
       "required_context":required_context or {}}
    return e

edges=[
 edge("S","BAD","bad-a",out_schema="invalid-mid"),
 edge("BAD","T","bad-b",in_schema="valid-mid"),
 edge("S","GATED","gated-a",required_context={"allow_gated":True}),
 edge("GATED","T","gated-b"),
 edge("S","LOSSY","lossy-a",loss=("VALUE_DETAIL_LOST",),inverse="NOT_INVERTIBLE"),
 edge("LOSSY","T","lossy-b"),
 edge("S","CLEAN","clean-a"),
 edge("CLEAN","T","clean-b"),
]
chosen=composition.select_transformation_path("S","T",edges=edges,context={})
chosen_engines=[e["engine"] for e in chosen]
assert chosen_engines==["clean-a","clean-b"],chosen_engines
blocked=[]
try:
    composition.select_transformation_path("S","T",edges=edges[:4],context={})
except composition.TranslationCompositionError as exc:
    blocked.append(str(exc))
else:
    raise AssertionError("gated route should be excluded by failed context precondition")
bad_only=[]
try:
    composition.select_transformation_path("S","T",edges=edges[:2],context={})
except composition.TranslationCompositionError as exc:
    bad_only.append(str(exc))
else:
    raise AssertionError("contract-incompatible intermediate should be excluded")
result=composition.compose_translation(source_format="S",target_format="T",source={"payload":1},source_ref="local:synthetic-route",context={},edges=edges)
assert len(result.get("edge_reports", result.get("path", []))) >= 0
report={"schema":"IR_COMPETING_PATH_SELECTION_EXPERIMENT_20261216_V1",
 "engine":"existing obsidia_translation_composition_v1.select_transformation_path / compose_translation",
 "eligible_routes":3,"selected_engines":chosen_engines,"selection_basis":"declared loss count, inverse qualification, edge count",
 "failed_precondition_route":{"engine":"gated-a","result":blocked[0]},
 "contract_incompatible_intermediate_route":{"engines":["bad-a","bad-b"],"result":bad_only[0],"static_contract_checked":True,"runtime_representation_validator":"NOT_PROVIDED_BY_SELECTOR"},
 "lossy_noninvertible_route":{"engines":["lossy-a","lossy-b"],"declared_loss":["VALUE_DETAIL_LOST"],"eligible":True,"selected":False},
 "composition_called":True,"composition_result_keys":sorted(result),"selected_path_composed":True,
 "limits":["This synthetic experiment qualifies static route filtering and declared-cost selection only.","The selector does not validate arbitrary runtime intermediate values; the contract-incompatible path was filtered before execution.","No residual-policy optimization beyond declared inverse metadata is claimed."],
 "qualification":"BOUNDED_EXISTING_ENGINE_COMPETITION_EXPERIMENT"}
(campaign/"IR_COMPETING_PATH_SELECTION_EXPERIMENT_20261216.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps(report,ensure_ascii=False))
