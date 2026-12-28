import json,subprocess
from pathlib import Path
import pytest
import run_s35b2a as R
import run_s35b1 as B

def test_stage_real_copy(tmp_path):
    root=tmp_path/'root';root.mkdir();(root/'source.py').write_text('x=1\n');(root/'other.py').write_text('y=2\n')
    pack=tmp_path/'pack';(pack/'patches').mkdir(parents=True);(pack/'patches/source.py').write_text('x=3\n')
    old=B.sha(root/'source.py');new=B.sha(pack/'patches/source.py');dest=tmp_path/'candidate'
    inv=R.stage_source(root,dest,['other.py','source.py'],{'source.py':old},{'source.py':{'before':old,'after':new}},pack)
    assert B.sha(root/'source.py')==old and B.sha(dest/'source.py')==new
    assert (root/'other.py').read_bytes()==(dest/'other.py').read_bytes()
    assert inv['git_metadata_copied'] is False

def test_wrong_preimage_refused(tmp_path):
    root=tmp_path/'root';root.mkdir();(root/'source.py').write_text('x=1\n')
    with pytest.raises(ValueError,match='SOURCE_PIN_DRIFT'):R.stage_source(root,tmp_path/'candidate',[],{'source.py':'0'*64},{},tmp_path)

def test_required_missing(tmp_path):
    root=tmp_path/'root';root.mkdir()
    with pytest.raises(FileNotFoundError):R.stage_source(root,tmp_path/'candidate',[],{'missing.py':None},{},tmp_path)

def test_path_exclusions():
    for n in ('.git/config','secrets/x.py','keys/x.py','data/private_key.json','data/active_registry.json','file.pfx','file.pem','store.sqlite','../file.py','credentials.py','x/.env.json'):
        assert not R.select_path(n),n
    assert R.select_path('scripts/obsidia_test_contract.py')

def test_untracked_data_not_listed(tmp_path):
    subprocess.run(['git','init','-q',str(tmp_path)],check=True)
    (tmp_path/'source.py').write_text('x=1');(tmp_path/'untracked.json').write_text('{}');(tmp_path/'tracked.json').write_text('{}')
    subprocess.run(['git','-C',str(tmp_path),'add','tracked.json'],check=True)
    assert R.git_inventory(tmp_path)==['source.py','tracked.json']

def test_reference_compare():
    old={'nodes':[{'nodeid':f'test_{i}','outcome':'PASS' if i<711 else 'SKIP'} for i in range(835)]}
    assert R.compare_reference(old,old)['baseline_matches']
    new={'nodes':[dict(x) for x in old['nodes']]};new['nodes'][0]['outcome']='FAIL'
    assert R.compare_reference(old,new)['changed_nodes']==[{'nodeid':'test_0','before':'PASS','after':'FAIL'}]

def test_no_existing_destination(tmp_path):
    with pytest.raises(ValueError,match='CANDIDATE_ALREADY_EXISTS'):R.stage_source(tmp_path,tmp_path,[],{},{},tmp_path)
