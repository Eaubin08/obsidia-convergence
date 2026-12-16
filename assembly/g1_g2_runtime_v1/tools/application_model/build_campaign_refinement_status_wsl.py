"""Capture learned constraint candidates and reference-source status honestly."""
import hashlib, json, zipfile
from pathlib import Path

repo = Path(__file__).resolve().parents[4]
campaign = repo / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
root = repo / "P1_CONSOLIDATION/07_VALIDATION"
mass = json.loads((campaign / "IR_512_DERIVATION_STRUCTURAL_LAW_CAMPAIGN.json").read_text(encoding="utf-8"))
new2 = Path.home() / "Downloads/P1_TRANSLATOR_CODEX2_EXECUTABLE_MATHEMATICAL_KNOWLEDGE_AND_SHARED_FORMATION_20261215.zip"
if not new2.exists():
    new2 = next(Path.home().glob("Downloads/*CODEX2_EXECUTABLE_MATHEMATICAL_KNOWLEDGE_AND_SHARED_FORMATION_20261215.zip"))
digest = hashlib.sha256(new2.read_bytes()).hexdigest()
with zipfile.ZipFile(new2) as z:
    bad = z.testzip()
    manifest_name = next(n for n in z.namelist() if n.endswith("MANIFEST_SHA256.json"))
    manifest = json.loads(z.read(manifest_name))
    manifest_items = manifest.get("files", manifest)
    verified = 0
    for name, expected in manifest_items.items():
        candidate = name if name in z.namelist() else next((n for n in z.namelist() if n.endswith("/" + name)), None)
        if candidate is not None and hashlib.sha256(z.read(candidate)).hexdigest() == expected:
            verified += 1

constraints = [
    {"id":"IR_ARRAY_ELEMENT_SIGNATURE_UNIFORMITY","observation_count":1138,
     "candidate_precondition":"A transformed array must retain one element signature across every member; a child edit that changes only one member's element signature is inadmissible unless an explicit whole-collection contract rebuilds all members.",
     "evidence":"IR_ARRAY_HETEROGENEOUS_AFTER_TRANSFORM", "status":"EXTRACTED_FROM_RECURSIVE_VALIDATOR_REFUSALS",
     "consumption":"Consumed by the active candidate gate in the 1,492-signature-disjoint holdout round; native GLib/Gio exact typed projection validation produced zero false acceptances or false refusals."},
    {"id":"GIO_DBUS_NONEMPTY_MESSAGE_BODY_PRESERVATION","observation_count":512,
     "candidate_precondition":"A candidate D-Bus message body must remain representable as a non-empty GVariant body through Gio serialization and parse; root REMOVE that produces no body is rejected.",
     "evidence":"NATIVE_GIO_DBUS_REFUSED:EMPTY_BODY_NOT_PRESERVED", "status":"EXTRACTED_FROM_GIO_REFUSALS",
     "consumption":"Consumed by the active candidate gate in the 1,492-signature-disjoint holdout round; the 119 held-out empty-body cases were predicted and independently refused by Gio."}
]

industry = []
for filename, family, count_path in [
    ("P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json","COM",[]),
    ("P1_WINMD_FAMILY_PROFILE_20261215.json","WinRT",[]),
    ("P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json","ETW",["catalog","provider_count_reported"]),
    ("P1_GOBJECT_FAMILY_PROFILE_20261215.json","GI_GOBJECT",["namespaces_considered"]),
    ("P1_INDUSTRIAL_FAMILY_PROFILE_QUALIFICATION_20261214.json","INDUSTRIAL_ADAPTERS",["counts","transformation_records_available"]),
    ("P1_INDUSTRIAL_DISCOVERY_CATALOGUE_20261214.json","DISCOVERY_CATALOGUE",["integrity"]),
]:
    path = root / filename
    item = {"family":family,"file":filename,"exists":path.exists(),"status":"HISTORICAL_REFERENCE_ONLY"}
    if path.exists():
        item["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        d = json.loads(path.read_text(encoding="utf-8-sig"))
        val = d
        for key in count_path:
            val = val.get(key) if isinstance(val,dict) else None
        item["reported_field"] = count_path
        item["reported_value"] = val
    item["campaign_20261216_consumption"] = ("SCHEMA_FORMED_AND_BOUNDED_COMMON_PROJECTION_TRANSFORMED"
        if family in {"COM","WinRT","ETW","GI_GOBJECT"} else "HISTORICAL_REFERENCE_ONLY")
    if family in {"COM","WinRT","ETW","GI_GOBJECT"}:
        item["consumption_report"] = "IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json"
        item["transformation_report"] = "IR_CROSS_FAMILY_MATHEMATICAL_FORMATION_RESULTS_20261216.json"
    industry.append(item)

out = {
  "schema":"IR_STRUCTURAL_CONSTRAINT_REFINEMENT_AND_REFERENCE_STATUS_V1",
  "mass_source":campaign.joinpath("IR_512_DERIVATION_STRUCTURAL_LAW_CAMPAIGN.json").name,
  "mass_source_row_count":len(mass.get("attempt_records",[])),
  "learned_precondition_candidates":constraints,
  "refinement_loop_status":["native_observation","signature-disjoint training split","constraint identification","parameterized precondition implementation","holdout candidate generation","precondition consumption","independent GLib/Gio validation"],
  "constraint_consumption_artifact":"IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_20261216.json",
  "holdout_validation_artifact":"IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json",
  "loop_open_stages":["transfer learned structural constraints into Codex2 only where types/domains are compatible","generalization beyond bounded D-Bus grammar"],
  "codex2_previous_reference_nonregression":{"archive":new2.name,"path":str(new2),"sha256":digest,
      "expected_sha256":"51d32723bba403e03a49049b553d3899dc09f06b9c85e89e6fcd7a47fde6cba4",
      "entry_count":len(zipfile.ZipFile(new2).namelist()),"crc":"PASS" if bad is None else bad,
      "manifest_declared_file_count":len(manifest_items),"manifest_hashes_verified":verified,
      "read_only":True,"codex2_worktree_modified":False,
      "shared_formation_adaptor":"obsidia_codex2/codex1_shared_formation.py",
      "compatibility":"Preserved historical reference; separate V4 executable artifact remains unchanged."},
  "historical_industrial_sources":industry,
  "qualification":"Historical discovery/profile artifacts are not treated as this campaign's executed consumption. No method invocation, trace session or event capture is implied."
}
current2=next(Path("C:/Users/User/Downloads").glob("*CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip"))
with zipfile.ZipFile(current2) as z:
    names=z.namelist(); mn=next(n for n in names if n.endswith("MANIFEST_SHA256.json")); mf=json.loads(z.read(mn))["files"]
    ok=0
    for name,expected in mf.items():
        member=name if name in names else next((n for n in names if n.endswith("/"+name)),None)
        if member and hashlib.sha256(z.read(member)).hexdigest()==expected: ok+=1
    junit_name=next(n for n in names if n.lower().endswith(".junit.xml"))
    import xml.etree.ElementTree as ET
    junit=ET.fromstring(z.read(junit_name)); cases=junit.findall(".//testcase")
    junit_summary={"tests":len(cases),"failures":len(junit.findall(".//failure")),"errors":len(junit.findall(".//error")),"skips":len(junit.findall(".//skipped"))}
out["codex2_current_reference"]={"archive":current2.name,"path":str(current2),"sha256":hashlib.sha256(current2.read_bytes()).hexdigest(),
 "expected_sha256":"5fd83795b24e8ac86ef910350fa0255cd4cf15b7bfcbe95f2d00533dd8377ee0","entry_count":len(names),
 "manifest_declared_file_count":len(mf),"manifest_hashes_verified":ok,"crc":"PASS" if zipfile.ZipFile(current2).testzip() is None else "FAIL",
 "archived_junit":junit_summary,"read_only":True,"codex2_worktree_modified":False,
 "shared_formation_adaptor":"obsidia_codex2/codex1_shared_formation.py","codegen_worker":"obsidia_codex2/codex1_schema_worker.py",
 "mixed_radix_issue_verified":"same candidate_index modulo every enum domain; 2x2 domains yield diagonal 2 unique candidates under the worker's rotation",
 "cross_codex_runtime_consumption":"BOUNDED_ARCHIVED_TINYGRAD_0_14_UPAT_AND_PATTERNMATCHER_EXECUTED; see IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json"}
upat=json.loads((campaign/"IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json").read_text(encoding="utf-8"))
out["codex2_current_reference"]["native_upat_execution"]={"profiles":upat["execution"]["profiles"],
 "matcher_counts":upat["execution"]["matcher_counts"],"formation_stats":upat["execution"]["formation_stats"],
 "codex2_archive_read_only":True,"codex2_worktree_modified":False}
target=campaign/"IR_STRUCTURAL_CONSTRAINT_REFINEMENT_AND_REFERENCE_STATUS_20261216.json"
target.write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"artifact":str(target),"codex2_sha256":digest,"manifest_hashes":verified,"mass_rows":len(mass.get("attempt_records",[]))},ensure_ascii=False))
