import hashlib,json
from pathlib import Path
repo=Path(__file__).resolve().parents[4]
campaign=repo/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
old=json.loads((campaign/"CAMPAIGN_SOURCE_SCOPE.json").read_text(encoding="utf-8-sig"))
paths=list(old.get("files_touched",[]))
new=[
"assembly/g1_g2_runtime_v1/tools/application_model/aggregate_mass_structural_campaign_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/build_campaign_refinement_status_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_competing_structural_path_selection_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/update_campaign_checkpoint_20261216.py",
"assembly/g1_g2_runtime_v1/tools/application_model/build_campaign_source_scope_20261216.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_learned_constraint_holdout_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_dynamic_composition_execution_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_shared_non_singleton_generation_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/build_cross_codex_learned_constraint_handoff.py",
"assembly/g1_g2_runtime_v1/tools/application_model/consume_historical_industrial_contracts.py",
"assembly/g1_g2_runtime_v1/tools/application_model/transform_industrial_contract_projections_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/build_cross_family_formation_report.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_composition_equivalence_profiles_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_mass_structural_law_campaign_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/export_new_source_additions_patch.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_archived_codex2_shared_upat_formation.py",
"assembly/g1_g2_runtime_v1/tools/application_model/package_structural_transformation_campaign_20261216.py",
"assembly/g1_g2_runtime_v1/tools/application_model/active_structural_constraint_learning_v1.py",
"assembly/g1_g2_runtime_v1/tools/application_model/run_persistent_structural_induction_wsl.py",
"assembly/g1_g2_runtime_v1/tools/application_model/build_industrial_fidelity_convergence_20261216.py",
"assembly/g1_g2_runtime_v1/tools/application_model/acquire_etw_manifest_field_schemas_20261216.ps1",
"assembly/g1_g2_runtime_v1/tools/application_model/verify_codex2_readonly_interop_20261216.py",
"assembly/g1_g2_runtime_v1/tools/application_model/package_persistent_structural_learning_campaign_20261216.py",
]
for rel in new:
 p=repo/rel
 paths.append({"path":rel,"session_start_status":"NEW_THIS_CAMPAIGN","sha256_current":hashlib.sha256(p.read_bytes()).hexdigest(),"included_as":"complete_current_source"})
rel="assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py"
p=repo/rel
paths.append({"path":rel,"session_start_status":"PREEXISTING_UNTRACKED_MODIFIED_THIS_CAMPAIGN","sha256_current":hashlib.sha256(p.read_bytes()).hexdigest(),"included_as":"complete_current_source","baseline_delta":"not captured; do not claim exact diff"})
dedup={}
for entry in paths:
 key=entry.get("path") if isinstance(entry,dict) else entry
 dedup[key]=entry
paths=list(dedup.values())
out={"schema":"OBSIDIA_CAMPAIGN_SOURCE_DELTA_SCOPE_V1","campaign":"P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216",
 "branch":old.get("branch"),"head_at_user_report":old.get("head_at_user_report"),"files":paths,
 "preexisting_untracked_sources":[x["path"] for x in paths if isinstance(x,dict) and x.get("session_start_status") in {"UNTRACKED_EXISTING_WIP","PREEXISTING_UNTRACKED_MODIFIED_THIS_CAMPAIGN"}],
 "unrelated_worktree_wip_included":False,"codex2_worktree_modified":False,"commit":False,"push":False,"reset":False,"stash":False,
 "baseline_delta_limit":"Exact before-session blobs were not captured for the three previously identified source files; the preexisting schema grammar source also lacks an exact starting blob in this checkpoint. Their current complete source is included for review; do not interpret it as a precise session delta. Newly created campaign sources are complete and hashed.",
 "full_worktree_git_diff":"INTENTIONALLY_NOT_INCLUDED: worktree contains unrelated preexisting WIP; campaign-scoped files are individually enumerated above."}
(campaign/"CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
old["files_touched"]=paths
old["continuation_source_delta_scope"]="CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json"
old["current_campaign_additions"]=[x["path"] for x in paths if isinstance(x,dict) and x.get("session_start_status")=="NEW_THIS_CAMPAIGN"]
(campaign/"CAMPAIGN_SOURCE_SCOPE.json").write_text(json.dumps(old,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"new_sources":len(new),"preexisting_wip":len(out["preexisting_untracked_sources"]),"scope":str(campaign/"CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json")}))
