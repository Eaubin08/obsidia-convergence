"""Local integration of existing adapters; no agent, no production authority."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
D=Path.home()/'Downloads'; R=Path.home()/'OBSIDIA_CONSOLIDATION_P1_TMP'; RT=R/'assembly/g1_g2_runtime_v1'; B=Path.home()/'OBSIDIA_X138_BRODY'
sha=lambda b:hashlib.sha256(b).hexdigest()
def run(args,cwd=R):
    p=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'})
    if p.returncode: raise RuntimeError(p.stdout+'\n'+p.stderr)
    return p.stdout.strip()
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def main():
    require(run(['git','rev-parse','HEAD'])=='6f091febebfe0a17e1a74786629a75de64aa0cb0','HEAD_CHANGED')
    require(run(['git','branch','--show-current'])=='p1-real-usage-01','BRANCH_CHANGED')
    require(shutil.disk_usage(D).free>6*1024**3,'DISK_RESERVE')
    target=RT/'p1_heritage_integration'; require(not target.exists(),'TARGET_ALREADY_EXISTS')
    before=run(['git','status','--porcelain']); work=Path(tempfile.mkdtemp(prefix='P1_NATIVE_01_',dir=D)); stage=work/'package'; stage.mkdir()
    report={'scope':'LOCAL_NATIVE_LAB_THEN_ADDITIVE_INSTALL','head':run(['git','rev-parse','HEAD']),'checks':{},'release':'HOLD'}
    try:
        for name in ('P1_C01_adapter.py','P1_C02_persistance.py','P1_C03_ordonnancement.py'):
            shutil.copyfile(D/name,stage/name)
        with zipfile.ZipFile(D/'OBSIDIA_TOOLING_V041.zip') as z:
            for name in ('obsidia_tooling/__init__.py','obsidia_tooling/heritage.py','LICENSE','README.md','KNOWN_LIMITATIONS.md','pyproject.toml'):
                if name not in z.namelist(): continue
                p=stage/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(z.read(name))
        evidence=json.loads((D/'P1_C01_REJEU_NATIF.json').read_text(encoding='utf-8'))
        for m in evidence['mapping']:
            raw=subprocess.check_output(['git','-C',str(B),'show','f72f421ef3a428151978ff427e16ee8e231fae6a:'+m['archive_path']]); require(sha(raw)==m['sha256'],'BRODY_SOURCE_HASH_MISMATCH')
            p=work/m['lab_path']; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(raw)
        sys.path[:0]=[str(stage),str(RT),str(R)]; os.chdir(RT)
        from obsidia_tooling import scan_heritage_source
        from P1_C01_adapter import prepare
        import obsidia_p1_functional_reunification_v1 as F
        reports=[scan_heritage_source(n,root=work,runtime_roots=('runtime',)) for n in ('historical','runtime')]
        a=prepare(work,reports,[('historical','f72f421e'),('runtime','f72f421e')],qualification=['static observation'],stop=['no execution'])
        c=a['request']; contract=F.contrat(c); require(contract['autorise_une_modification'] is False,'AUTHORITY')
        inv=F.inventorier(c); cla=F.classer(inv); comp=F.comparer(inv,cla,{}); prop=F.proposer(inv,comp,c)
        (work/'C01.json').write_text(json.dumps({'adapter':a,'contract':contract,'inventory':inv,'classification':cla,'comparison':comp,'proposal':prop},ensure_ascii=False),encoding='utf-8'); report['checks']['C01']='PASS'
        lab=work/'lab'; b02=D/'P1_B02_CAPITALISATION.json'
        for mode in ('import','verify','import'):
            out=run([sys.executable,'-B',stage/'P1_C02_persistance.py','--p1',R,'--b02',b02,'--lab',lab,'--mode',mode]); report['checks'].setdefault('C02',[]).append(out)
        report['checks']['C03']=run([sys.executable,'-B',stage/'P1_C03_ordonnancement.py','--p1',R,'--b02',b02,'--lab',lab,'--out',work/'C03.json'])
        require(run(['git','status','--porcelain'])==before,'WORKTREE_CHANGED_DURING_TEST')
        # Additive installation only: existing canonical modules are not edited.
        (stage/'__init__.py').write_text('"""P1 heritage adapters; explicit local invocation only."""\n',encoding='utf-8')
        stage.rename(target); report['installed']={str(p.relative_to(R)):sha(p.read_bytes()) for p in target.rglob('*') if p.is_file()}; report['status']='ADAPTERS_INSTALLED_NATIVE_REPLAY_PASS'; report['remaining']=['CANONICAL_SERVICE_REGISTRATION','LOT06_BINDING','SCHEDULER_LIVE_BINDING','C04_FULL_CONTROLS','B01_COMPLETE']
    except Exception as e:
        report['status']='BLOCKED'; report['error']=str(e); raise
    finally:
        report['work_directory']=str(work); report['git_status_after']=run(['git','status','--porcelain']); (work/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        out=D/(work.name+'_RETOUR.zip')
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for name in ('REPORT.json','C01.json','C03.json'):
                if (work/name).exists(): z.write(work/name,name)
        print('RETOUR =',out); print('STATUS =',report['status'])
if __name__=='__main__': main()
