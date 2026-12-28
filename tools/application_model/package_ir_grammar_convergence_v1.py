from __future__ import annotations
import difflib, hashlib, json, os, shutil, subprocess, tempfile, zipfile
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215'
VALIDATION=ROOT/'P1_CONSOLIDATION/07_VALIDATION'
PREV=VALIDATION/'P1_TRANSLATOR_CODEX1_IR_SUFFICIENCY_APPLICATION_REVERSE_CONVERGENCE_20261215.zip'
CODEX2=Path(r'C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_IR_SUFFICIENCY_INDUSTRIAL_REVERSE_CONVERGENCE_20261215.zip')
PREV_SHA='2e95e7459b1f1f2141543698b84c70221463fdea9bf927ffbd7cc9527c197e3c'
CODEX2_SHA='92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0'
DEST=VALIDATION/'P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215.zip'
DOWNLOAD=Path(r'C:\Users\User\Downloads')/DEST.name


def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read_json(p): return json.loads(p.read_text(encoding='utf-8-sig'))

if DEST.exists() or DOWNLOAD.exists():
    raise SystemExit('Refusing to overwrite an existing final archive.')
if sha_file(PREV)!=PREV_SHA or sha_file(CODEX2)!=CODEX2_SHA:
    raise SystemExit('Reference pack hash mismatch; packaging stopped.')

# Generate a scoped complete diff against the prior audited Codex1 pack.
changed_sources={
 'assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py':ROOT/'assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py',
 'assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py':ROOT/'assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py',
 'assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py':ROOT/'assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py',
 'assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json':ROOT/'assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json',
 'assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py':ROOT/'assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py',
 'assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py':ROOT/'assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py',
 'tools/application_model/build_ir_grammar_convergence_v1.py':ROOT/'tools/application_model/build_ir_grammar_convergence_v1.py',
 'tools/application_model/finalize_ir_grammar_convergence_v1.py':ROOT/'tools/application_model/finalize_ir_grammar_convergence_v1.py',
}
lines=[]
with zipfile.ZipFile(PREV) as z:
    for rel,path in changed_sources.items():
        old_name=rel
        old_text=z.read(old_name).decode('utf-8',errors='replace') if old_name in z.namelist() else ''
        new_text=path.read_text(encoding='utf-8-sig')
        if old_text==new_text: continue
        old_label=rel if old_name in z.namelist() else '/dev/null'
        lines.extend(difflib.unified_diff(old_text.splitlines(keepends=True),new_text.splitlines(keepends=True),
            fromfile='a/'+old_label,tofile='b/'+rel,n=3))
(OUT/'P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215_COMPLETE.diff').write_text(''.join(lines),encoding='utf-8')

with tempfile.TemporaryDirectory(prefix='p1_ir_grammar_pack_') as temp_name:
    stage=Path(temp_name)/'P1_IR_GRAMMAR_CONVERGENCE_20261215'
    stage.mkdir()
    payload_paths=[
      'assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py',
      'assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py',
      'assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py',
      'assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json',
      'assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py',
      'assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py',
      'tools/application_model/build_ir_grammar_convergence_v1.py',
      'tools/application_model/finalize_ir_grammar_convergence_v1.py',
      'tools/application_model/package_ir_grammar_convergence_v1.py',
      'P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md',
      'P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json',
      'P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json',
      'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONSOLIDATED_JUNIT_20261215.xml',
      'P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_FIVE_REPAIRS_JUNIT_20261215.xml',
    ]
    payload_paths += ['P1_CONSOLIDATION/07_VALIDATION/P1_IR_GRAMMAR_CONVERGENCE_20261215/'+str(p.relative_to(OUT)).replace('\\','/')
                      for p in OUT.rglob('*') if p.is_file()]
    for rel in sorted(set(payload_paths)):
        src=ROOT/rel
        if not src.is_file(): raise SystemExit(f'Missing required payload: {rel}')
        dst=stage/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
    ref_dir=stage/'references'
    ref_dir.mkdir()
    shutil.copyfile(PREV,ref_dir/'P1_TRANSLATOR_CODEX1_IR_SUFFICIENCY_APPLICATION_REVERSE_CONVERGENCE_20261215.zip')
    shutil.copyfile(CODEX2,ref_dir/'CODEX2_IR_SUFFICIENCY_READ_ONLY_20261215.zip')

    qualification=read_json(OUT/'P1_IR_GRAMMAR_CONVERGENCE_QUALIFICATION_20261215.json')
    checkpoint=read_json(ROOT/'P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json')
    report={
      'schema':'P1_IR_GRAMMAR_CONVERGENCE_PACKAGE_REPORT_V1','created_utc':datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z'),
      'branch':'repair/p1-governed-build-convergence','current_head_read_only':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
      'previous_codex1_pack_sha256':PREV_SHA,'codex2_reference_sha256':CODEX2_SHA,'codex2_reference_mode':'READ_ONLY_ARCHIVE; no sources integrated; worktree not modified',
      'qualification':qualification['tests'],'historical_12_token_alphabet_preserved':True,'new_canonical_tokens':0,
      'codex1_codex2_counterexample_variants':26,'deduplicated_groups':23,'lean_strict_compile':'PASS','dbus_gio_roundtrip':'NATIVE_PARSE_ACCEPTED',
      'checkpoint_status':{'KX108_ONLY':True,'FREEZE':'HOLD','RELEASE':'HOLD'},'universal_sufficiency_proved':False,'minimality_proved':False,
      'gtk4_installed':False,'atspi_registry_active_application_qualified':False,
      'contents':'complete current changed sources/tests/contracts, all nine required research deliverables, prior Codex1 pack, read-only Codex2 pack, checkpoint/source manifest, capability matrix, JUnit, scoped diff and SHA-256 manifest'}
    (stage/'PACKAGE_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    files=sorted(p for p in stage.rglob('*') if p.is_file())
    manifest=''.join(f'{sha_file(p)}  {p.relative_to(stage).as_posix()}\n' for p in files)
    (stage/'MANIFEST.sha256').write_text(manifest,encoding='ascii')
    # The manifest covers every payload except itself to avoid a self-referential digest.
    tmp=DEST.with_suffix('.tmp.zip')
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(stage).as_posix())
    with zipfile.ZipFile(tmp,'r') as z:
        bad=z.testzip()
        if bad: raise SystemExit(f'ZIP CRC failure: {bad}')
        manifest_lines=z.read('MANIFEST.sha256').decode('ascii').splitlines()
        for line in manifest_lines:
            digest,rel=line.split('  ',1)
            if sha_bytes(z.read(rel))!=digest: raise SystemExit(f'ZIP manifest mismatch: {rel}')
        if sha_bytes(z.read('references/P1_TRANSLATOR_CODEX1_IR_SUFFICIENCY_APPLICATION_REVERSE_CONVERGENCE_20261215.zip'))!=PREV_SHA:
            raise SystemExit('embedded Codex1 archive hash mismatch')
        if sha_bytes(z.read('references/CODEX2_IR_SUFFICIENCY_READ_ONLY_20261215.zip'))!=CODEX2_SHA:
            raise SystemExit('embedded Codex2 archive hash mismatch')
        count=len(z.namelist())
    os.replace(tmp,DEST)
    shutil.copyfile(DEST,DOWNLOAD)

zip_hash=sha_file(DEST)
if sha_file(DOWNLOAD)!=zip_hash: raise SystemExit('Downloads copy hash mismatch')
(DEST.with_suffix(DEST.suffix+'.sha256')).write_text(f'{zip_hash}  {DEST.name}\n',encoding='ascii')
print(json.dumps({'zip':str(DEST),'downloads_copy':str(DOWNLOAD),'sha256':zip_hash,'entries':count,'bytes':DEST.stat().st_size},indent=2))
