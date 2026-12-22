import json
from pathlib import Path
repo=Path(__file__).resolve().parents[4]
campaign=repo/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
d=json.loads((campaign/"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json").read_text(encoding="utf-8"))
p=d["structural_projection_campaign"]
families={}
for family,stats in d["families"].items():
    proj=p["counts"][family]
    families[family]={"historical_contracts_retrieved_and_normalized":stats["contracts_retrieved"],"schema_formed":stats["schema_formed"],
      "schema_refused":stats.get("schema_refused",0),"distinct_structural_shape_candidates":stats["distinct_normalized_shapes"],
      "projection_contracts_structurally_transformed":proj["sample_contracts"],"transformation_attempts":proj["transformation_attempts"],
      "transformations_passed_native_and_reversed":proj["passed"],"reverse_reconstructions":proj["passed"],"transform_refusals":proj["refused"],
      "native_declaration_invoked":False}
out={"schema":"IR_CROSS_FAMILY_MATHEMATICAL_FORMATION_RESULTS_V1","source_report":"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json",
 "families":families,"common_mechanism":{"normalization":"one shared declaration record with identity, ordered parameter sequence, type labels, direction/nullability, return label, cardinality, relationships/metadata",
  "formation":"one Draft 2020-12 JSON Schema contract and validator applied to every family","projection":"one common typed GLib structure `(sssa(ss)is)` for bounded metadata projection",
  "transformations":["REMOVE","INSERT","REPLACE","PERMUTE"],"native_validator":"GLib/Gio","inverse":"shared target plus sealed residual reverse"},
 "family_specific_constraints":{"COM":"library/type GUID, member id, invocation kind, VT tags and parameter flags retained as labels",
  "WinRT":"assembly/type/method metadata tokens, generic count, attributes, property/event declarations retained",
  "GI":"namespace, GType/info kind, argument direction, nullability, return tag and GError flag retained",
  "ETW":"provider GUID, event ID/version/opcode/channel/level/task/keywords and message template; payload field types absent from historical profile"},
 "inventory_reconciliation":{"reported_historical_records":154969,"contracts_normalized_in_current_projection":sum(x["historical_contracts_retrieved_and_normalized"] for x in families.values()),
  "difference_not_synthetically_filled":154969-sum(x["historical_contracts_retrieved_and_normalized"] for x in families.values()),
  "notes":"Counts reflect available family profile declarations enumerated by this adapter; historical total also includes records/observations/forms not all materialized in these four profile files."},
 "limits":["Transformations operate on a common typed projection of authentic declarations; they do not mutate/register/invoke COM or WinRT interfaces, GI members, or ETW providers.",
  "ETW provider/event declarations do not establish emitted event data; payload field types were absent from the source profile.","Identity labels are provenance fields, not independent attestation.","COM/WinRT/GI/ETW native behavior and semantic equivalence are not inferred."],
 "qualification":"HISTORICAL_DECLARATIONS_CONSUMED_BY_SHARED_FORMATION_AND_BOUNDED_COMMON_PROJECTION_LAWS"}
target=campaign/"IR_CROSS_FAMILY_MATHEMATICAL_FORMATION_RESULTS_20261216.json"
target.write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"report":str(target),"contracts":out["inventory_reconciliation"]["contracts_normalized_in_current_projection"],"difference":out["inventory_reconciliation"]["difference_not_synthetically_filled"]}))
