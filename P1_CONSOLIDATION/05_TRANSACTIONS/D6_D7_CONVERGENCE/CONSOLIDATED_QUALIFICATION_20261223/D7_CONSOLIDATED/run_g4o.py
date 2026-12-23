"""Lanceur G4O : scénarios G4E/G4H/G4I rejoués dans le monde de laboratoire S34 contre le runtime consolidé."""
import argparse,json,os,secrets,subprocess,sys,tempfile
from pathlib import Path
from run_lab import check,run_suite

def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',required=True);p.add_argument('--local-only',action='store_true');p.add_argument('--regression',action='store_true');a=p.parse_args()
    root=Path(a.runtime).resolve(strict=True);pack=Path(__file__).resolve().parent
    if root==pack or root in pack.parents or pack in root.parents:raise SystemExit('HOLD_PACK_NOT_DETACHED')
    if os.name!='nt' and not a.local_only:raise SystemExit('HOLD_WINDOWS_REQUIRED_FOR_PHYSICAL_RECOVERY; use --local-only for nonphysical tests')
    m=json.loads((pack/'MANIFEST.json').read_text(encoding='utf-8'));check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    print('S32_RUNTIME_HASHES_VERIFIED='+str(len(m['runtime_sha256'])),flush=True)
    with tempfile.TemporaryDirectory(prefix='p1-s34d7-lab-') as td:
        scratch=Path(td).resolve();app=scratch/'appdata';app.mkdir();gitcfg=scratch/'gitconfig';gitcfg.write_text('',encoding='utf-8')
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('OBSIDIA_','PYTEST_','S34_','P1_LAB_','GIT_'))}
        env.update(PYTHONPATH=os.pathsep.join([str(root),str(root/'scripts')]),P1_LAB_RUNTIME=str(root),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',LOCALAPPDATA=str(app),APPDATA=str(app),S34_D_LAB_ROOT=str(scratch),OBSIDIA_ENV='TEST',OBSIDIA_KX108_SECRET_KEY=secrets.token_hex(32),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=str(gitcfg),GIT_TERMINAL_PROMPT='0')
        files=['test_g4o_on_s34_world.py']
        result=run_suite(pack,scratch,env,'G4O_ON_S34_WORLD',files,14)
    check(root,m['runtime_sha256']);check(pack,m['pack_sha256'])
    print('CHECKED_RUNTIME_SOURCES_UNCHANGED=True\nLAB_TEMPORARY_STORES_REMOVED=True')
    print('G4O_ON_S34_WORLD_PASS='+str(result[4]))
    return 0 if result[4] else 1
if __name__=='__main__':raise SystemExit(main())
