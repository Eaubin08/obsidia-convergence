from __future__ import annotations
import hashlib, json, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215'
CHECKPOINT=ROOT/'P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json'
SOURCE_MANIFEST=ROOT/'P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json'
CAPABILITY=ROOT/'P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md'
RUN='20261215T053406+0100'

def sha_bytes(value): return hashlib.sha256(value).hexdigest()
def sha_file(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write_json(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

# Preserve exact current bytes before the global documents are refreshed.
checkpoint_before=CHECKPOINT.read_bytes()
manifest_before=SOURCE_MANIFEST.read_bytes()
(OUT/'CHECKPOINT_GLOBAL_PRE_IR_GRAMMAR_CONVERGENCE_20261215.json').write_bytes(checkpoint_before)
(OUT/'SOURCE_MANIFEST_PRE_IR_GRAMMAR_CONVERGENCE_20261215.json').write_bytes(manifest_before)
write_json(OUT/'P1_IR_GLOBAL_STATE_PRE_UPDATE_SHA256_20261215.json',{
 'checkpoint_sha256_before':sha_bytes(checkpoint_before),'source_manifest_sha256_before':sha_bytes(manifest_before),
 'checkpoint_backup':'CHECKPOINT_GLOBAL_PRE_IR_GRAMMAR_CONVERGENCE_20261215.json',
 'source_manifest_backup':'SOURCE_MANIFEST_PRE_IR_GRAMMAR_CONVERGENCE_20261215.json',
 'preservation':'Exact pre-update bytes copied before parse/update; original key casing and distinct legacy keys retained.'})

# Append a current capability note without re-encoding the historical mixed-encoding matrix.
section=b'''\n\n## IR grammar / application sufficiency continuation - 15 December 2026\n\nThe historical 12-token IR alphabet remains unchanged. This pass adds an isolated typed grammar candidate with percent-escaped scoped identities, native scalar/container types, operator descriptors, typed relation domains, explicit epistemic phases, constraints, ordered operands, loss boundaries and structural reverse for bounded JSON-compatible contract trees. The application projection verifier now rejects duplicate IDs before dictionary insertion and rejects undeclared node kinds, epistemic statuses and relations after digest recomputation; declared extensions are explicitly partial and unqualified.\n\nThe independent Codex 2 archive was verified read-only (SHA256 92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0). Its 8 counterexamples and the 18 Codex 1 cases are preserved as 26 variants grouped into 23 distinction classes. No source was integrated from the Codex 2 worktree. Models A/B/C are compared; no new canonical token is adopted and no universal sufficiency or irreducibility claim is made.\n\nQualification: 175 PASS, 0 failures, 0 errors, 0 skips across the application-model, grammar, IR, reverse, trace, sufficiency and composition suites. Lean 4.36.0 strict compilation passed for the bounded candidate model; runtime Python conformance is not formally proven. A WSL fallback import path was corrected and its five affected tests pass.\n\nAT-SPI bindings, bus and registry are available, but GTK 4 is not installed and no controlled accessible GTK application has been qualified. APT simulation proposes 13 packages, 20.21 MiB installed and 5.09 MiB downloaded; no packages were installed. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.\n'''
raw=CAPABILITY.read_bytes()
if b'## IR grammar / application sufficiency continuation - 15 December 2026' not in raw:
    CAPABILITY.write_bytes(raw+section)

now=datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
checkpoint=json.loads(CHECKPOINT.read_text(encoding='utf-8-sig'))
summary={
 'as_of_utc':now,'campaign':'P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215',
 'previous_codex1_pack_sha256':'2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c',
 'codex2_reference_pack_sha256':'92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0',
 'codex2_read_only':True,'codex2_sources_integrated':False,'raw_descriptor_reference':137804,
 'counterexample_variants':26,'deduplicated_distinction_classes':23,
 'models':{'A':'historical 12-token alphabet/contracts preserved; complete historical grammar not scored','B':'typed grammar candidate, tests pass, universal sufficiency open','C':'hypothetical expanded alphabet, not implemented or promoted'},
 'verifier':{'duplicate_ids':'REJECTED_BEFORE_MAP_INSERTION','unknown_node_kind':'REJECTED_UNLESS_DECLARED_UNQUALIFIED_EXTENSION','unknown_epistemic_status':'REJECTED_UNLESS_DECLARED_UNQUALIFIED_EXTENSION','unknown_relation':'REJECTED_UNLESS_DECLARED_UNQUALIFIED_EXTENSION'},
 'tests':{'tests':175,'passed':175,'failures':0,'errors':0,'skipped':0,'junit':'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONSOLIDATED_JUNIT_20261215.xml'},
 'lean':{'version':'4.36.0','strict_compile':'PASS','axiom_report':'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215/formal/LEAN_STRICT_COMPILATION_AND_AXIOMS.txt','runtime_conformance_proved':False},
 'native_reverse':{'json_compatible_tree_profiles':1,'dbus_gio_profile':'NATIVE_PARSE_ACCEPTED','method_invoked':False,'source_copy_used':False,'byte_identity':False,'behavioral_equivalence':False},
 'atspi':{'pyatspi_installed':True,'gi_atspi_installed':True,'bus_active':True,'registry_owner_active':True,'gtk4_installed':False,'controlled_application_qualified':False,'gtk_plan':'13 packages; 20.21 MiB installed; 5.09 MiB download; simulation only'},
 'wsl_import_path_fix':'WSL module import now targets the canonical runtime directory; five targeted tests PASS.',
 'canonical_tokens_added':0,'universal_sufficiency_established':False,'irreducible_new_primitive_demonstrated':False,
 'KX108_ONLY':True,'FREEZE':'HOLD','RELEASE':'HOLD','git_mutations':False}
checkpoint['campaign_scope']['IR_GRAMMAR_CONVERGENCE_20261215']={
 'status':'BOUNDED_TYPED_GRAMMAR_AND_REVERSE_CANDIDATE; NO UNIVERSAL SUFFICIENCY CLAIM',
 'paths':['P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215','assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py','assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py']}
checkpoint['latest_codex1_ir_grammar_convergence']=summary
checkpoint['product1_codex1_ir_grammar_convergence_20261215']=summary
# Correct prior dependency statement with the current observed runtime fact while retaining the prior application unqualification.
if isinstance(checkpoint.get('latest_application_models_codex1'),dict):
    checkpoint['latest_application_models_codex1']['atspi']='pyatspi and GI Atspi bindings installed; session bus and registry owner active in current WSLg; GTK4/application action profile still not qualified.'
if isinstance(checkpoint.get('product1_codex1_ir_sufficiency_application_reverse_20261215'),dict):
    old=checkpoint['product1_codex1_ir_sufficiency_application_reverse_20261215']
    old['atspi_current_observation']={'bindings_installed':True,'session_bus_active':True,'registry_owner_active':True,'gtk4_installed':False,'controlled_application_qualified':False}
checkpoint['as_of_utc']=now
checkpoint['updated_utc']=now
write_json(CHECKPOINT,checkpoint)

# Update the global source manifest by path, retaining all pre-existing entries and key casing.
manifest=json.loads(SOURCE_MANIFEST.read_text(encoding='utf-8-sig'))
paths=[
 'assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py',
 'assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py',
 'assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py',
 'assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json',
 'assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py',
 'assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py',
 'tools/application_model/build_ir_grammar_convergence_v1.py',
 'tools/application_model/finalize_ir_grammar_convergence_v1.py',
 'P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md',
 'P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json',
 'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONSOLIDATED_JUNIT_20261215.xml']
paths += ['P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215/'+p.name
          for p in OUT.rglob('*') if p.is_file() and p.name not in {'SOURCE_MANIFEST_PRE_IR_GRAMMAR_CONVERGENCE_20261215.json'}]
entries=manifest.get('files',[])
by_path={item.get('path'):i for i,item in enumerate(entries) if isinstance(item,dict) and isinstance(item.get('path'),str)}
for rel in sorted(set(paths)):
    file=ROOT/rel
    if not file.is_file(): continue
    row={'bytes':file.stat().st_size,'execution_location_preserved':True,'kind':'IR grammar convergence source or evidence',
         'path':rel.replace('\\','/'),'sha256':sha_file(file),'tracked_state':'current_worktree'}
    if rel in by_path: entries[by_path[rel]]=row
    else: by_path[rel]=len(entries); entries.append(row)
manifest['files']=entries
manifest['file_count']=len(entries)
manifest['updated_utc']=now
manifest['latest_ir_grammar_convergence']={'campaign':'P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215',
 'files':sorted(set(paths)),'tests':'175 PASS, 0 failure/error/skip','new_canonical_tokens':0,'FREEZE':'HOLD','RELEASE':'HOLD'}
write_json(SOURCE_MANIFEST,manifest)

print(json.dumps({'updated_utc':now,'checkpoint_sha256':sha_file(CHECKPOINT),'source_manifest_sha256':sha_file(SOURCE_MANIFEST),
 'source_manifest_file_count':manifest['file_count'],'capability_matrix_sha256':sha_file(CAPABILITY)},indent=2))
