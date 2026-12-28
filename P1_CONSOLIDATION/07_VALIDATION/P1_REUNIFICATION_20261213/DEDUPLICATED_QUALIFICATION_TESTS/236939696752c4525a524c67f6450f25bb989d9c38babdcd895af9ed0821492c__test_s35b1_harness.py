"""Synthetic harness-only tests. No native runtime, authority or historical proof."""
import io,json,os,tempfile,unittest,zipfile,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import run_s35b1 as b

class Harness(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.src=self.root/'downloads';self.dst=self.root/'stage';self.src.mkdir();self.dst.mkdir()
    def put(self,n,content):
        p=self.src/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content);return p
    def fill(self):
        for n in b.PUBLIC_REQUIRED:
            if n.endswith('.zip'):
                x=io.BytesIO()
                with zipfile.ZipFile(x,'w') as z:z.writestr('public.json','{}')
                self.put(n,x.getvalue())
            else:self.put(n,b'{}')
        for n in b.CODE_REQUIRED:self.put(n,b'x=1\n')
        self.put(f'{b.CREATE[0]}/lab/create_target_pre_contract.py',b'x=2\n')
    def test_exact_staging_and_excludes_other_files(self):
        self.fill();self.put(f'{b.C655}/src/helper.py',b'x=3\n');self.put(f'{b.C655}/src/live.sqlite',b'do not copy');self.put(f'{b.G4P}/founder.pfx',b'do not copy');self.put('unrelated.py',b'x=4')
        r=b.stage(self.src,self.dst)
        self.assertEqual(r['required_missing'],[])
        self.assertIn(f'{b.C655}/src/helper.py',r['staged'])
        self.assertFalse(any(n.endswith(('.sqlite','.pfx')) for n in r['staged']));self.assertNotIn('unrelated.py',r['staged'])
        for n,v in r['staged'].items():self.assertEqual(b.sha(self.src/n),v['sha256']);self.assertEqual(b.sha(self.dst/n),v['sha256'])
    def test_create_does_not_traverse_embedded_runtime(self):
        self.fill()
        for i in range(b.MAX_COUNT+1):
            self.put(f'{b.CREATE[0]}/lab/regression_before/runtime/f{i}.py',b'not valid python !')
        self.put(f'{b.CREATE[0]}/lab/regression_after/runtime/ignored.py',b'invalid !')
        r=b.stage(self.src,self.dst)
        self.assertEqual(r['required_missing'],[])
        self.assertFalse(any('regression_' in n for n in r['staged']))
        self.assertIn(f'{b.CREATE[0]}/lab/create_target_pre_contract.py',r['staged'])
    def test_create_native_precedence(self):
        self.fill();alt=f'{b.CREATE[1]}/lab/create_target_pre_contract.py';self.put(alt,b'x=3\n')
        r=b.stage(self.src,self.dst);self.assertNotIn(alt,r['staged'])
    def test_create_fallback(self):
        self.fill();(self.src/f'{b.CREATE[0]}/lab/create_target_pre_contract.py').unlink()
        alt=f'{b.CREATE[1]}/lab/create_target_pre_contract.py';self.put(alt,b'x=3\n')
        r=b.stage(self.src,self.dst);self.assertEqual(r['required_missing'],[]);self.assertIn(alt,r['staged'])
    def test_create_missing_blocks(self):
        self.fill();(self.src/f'{b.CREATE[0]}/lab/create_target_pre_contract.py').unlink()
        r=b.stage(self.src,self.dst);self.assertIn('CREATE_PRE_CONTRACT_BOTH_CANDIDATES_MISSING',r['required_missing'])
    def test_create_invalid_first_not_silently_bypassed(self):
        self.fill();self.put(f'{b.CREATE[0]}/lab/create_target_pre_contract.py',b'invalid !');self.put(f'{b.CREATE[1]}/lab/create_target_pre_contract.py',b'x=3\n')
        with self.assertRaises(SyntaxError):b.stage(self.src,self.dst)
    def test_limit_still_applies_to_selected_files(self):
        self.fill()
        with patch.object(b,'MAX_COUNT',1):
            with self.assertRaisesRegex(ValueError,'STAGING_LIMIT:'):b.stage(self.src,self.dst)
    def test_missing_is_reported_not_fabricated(self):
        r=b.stage(self.src,self.dst);self.assertEqual(r['staged'],{});self.assertTrue(r['required_missing'])
    def test_refuse_traversal(self):
        with self.assertRaises(ValueError):b.safe(self.src,'../stage')
    def test_refuse_symlink_file(self):
        outside=self.root/'outside.py';outside.write_text('x=1');p=self.src/'redirect.py';p.symlink_to(outside)
        with self.assertRaises(ValueError):b.safe(self.src,'redirect.py')
    def test_refuse_symlink_parent(self):
        outside=self.root/'outside';outside.mkdir();(outside/'source.py').write_text('x=1');(self.src/'redirect').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(ValueError):b.safe(self.src,'redirect/source.py')
    def test_private_marker_refused(self):
        with self.assertRaises(ValueError):b.check_public('public.json',b'{"value":"-----BEGIN PRIVATE KEY-----"}')
    def test_private_archive_member_refused(self):
        x=io.BytesIO()
        with zipfile.ZipFile(x,'w') as z:z.writestr('private.pfx',b'not a real key')
        with self.assertRaises(ValueError):b.check_public('public.zip',x.getvalue())
    def test_environment_no_secret_inheritance(self):
        scratch=self.root/'scratch';scratch.mkdir()
        with patch.dict(os.environ,{'OBSIDIA_KX108_SECRET_KEY':'SYNTHETIC_TEST_ONLY','GIT_DIR':'wrong','PYTEST_ADDOPTS':'wrong','USERPROFILE':'wrong','UNRELATED_TOKEN':'synthetic'},clear=False):
            env,d=b.make_env(self.root,scratch,self.dst,self.dst)
        self.assertNotIn('OBSIDIA_KX108_SECRET_KEY',env);self.assertNotIn('GIT_DIR',env);self.assertNotIn('PYTEST_ADDOPTS',env);self.assertNotIn('UNRELATED_TOKEN',env)
        self.assertEqual(Path(env['LOCALAPPDATA']),Path(env['USERPROFILE'])/'AppData'/'Local');self.assertEqual(d,Path(env['USERPROFILE'])/'Downloads')
    def test_exact_node_comparison(self):
        old=b.load(Path(b.__file__).parent/'NATIVE_NODE_INVENTORY.json')
        rows=[{'nodeid':x['nodeid'],'outcome':'PASS' if x['outcome']=='FAIL' else x['outcome']} for x in old['nodes'] if x['nodeid']!=b.PENDING]
        d=b.compare(old,{'nodes':rows});self.assertEqual(len(d['original_fail_recovered']),48);self.assertFalse(d['historical_authentication_test_executed']);self.assertFalse(d['missing_nodes']);self.assertFalse(d['previous_pass_regressions'])
        rows.pop();d=b.compare(old,{'nodes':rows});self.assertEqual(len(d['missing_nodes']),1)
    def test_observer_real_pytest_deselection(self):
        scratch=self.root/'scratch';scratch.mkdir();observer=self.root/'observer';observer.mkdir();out=self.root/'report';out.mkdir()
        import shutil
        shutil.copy2(Path(b.__file__).parent/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
        (self.src/'test_example.py').write_text('import pytest\ndef test_pass(): assert True\ndef test_skip(): pytest.skip("fixture HOLD RULELESS_VOTE_CANNOT_AUTHORIZE C132")\ndef test_not_run(): assert False\n')
        env,_=b.make_env(self.src,scratch,observer,out)
        proc=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','s35_baseline_capture','-p','no:cacheprovider','--deselect=test_example.py::test_not_run'],cwd=self.src,env=env,capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr);r=b.load(out/'NATIVE_NODE_INVENTORY.json');self.assertEqual(r['collected'],2);self.assertEqual(r['outcomes'],{'PASS':1,'SKIP':1})

    def _launch_fixture(self,old_sibling=False):
        import shutil
        scratch=self.root/'scratch';scratch.mkdir();observer=self.root/'observer';observer.mkdir();out=self.root/'report';out.mkdir()
        shutil.copy2(Path(b.__file__).parent/'s35_baseline_capture.py',observer/'s35_baseline_capture.py')
        (self.src/'test_boundary.py').write_text("import tempfile\nfrom pathlib import Path\ndef test_native_temp_boundary(tmp_path):\n    (tmp_path/'registry.sqlite').relative_to(Path(tempfile.gettempdir()).resolve())\n")
        env,_=b.make_env(self.src,scratch,observer,out)
        cmd=b.native_pytest_command(env,scratch)
        if old_sibling:cmd[cmd.index('--basetemp')+1]=str(scratch/'pytest')
        proc=subprocess.run(cmd,cwd=self.src,env=env,capture_output=True,text=True)
        return proc,b.load(out/'NATIVE_NODE_INVENTORY.json')
    def test_native_temp_child_process_accepts_correct_base(self):
        proc,report=self._launch_fixture();self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr);self.assertEqual(report['outcomes'],{'PASS':1})
    def test_native_temp_child_process_reproduces_r1_sibling_failure(self):
        proc,report=self._launch_fixture(old_sibling=True);self.assertEqual(proc.returncode,1);self.assertIn('ValueError',proc.stdout);self.assertEqual(report['outcomes'],{'FAIL':1})
    def test_mismatched_tmp_refused(self):
        scratch=self.root/'scratch';scratch.mkdir();env,_=b.make_env(self.src,scratch,self.dst,self.dst);env['TMP']=str(scratch)
        with self.assertRaisesRegex(ValueError,'NATIVE_TEMP_ROOT_MISMATCH'):b.native_pytest_command(env,scratch)
    def test_existing_base_refused(self):
        scratch=self.root/'scratch';scratch.mkdir();env,_=b.make_env(self.src,scratch,self.dst,self.dst);(scratch/'temp'/'pytest').mkdir()
        with self.assertRaisesRegex(ValueError,'NATIVE_PYTEST_BASE_ALREADY_EXISTS'):b.native_pytest_command(env,scratch)

if __name__=='__main__':unittest.main(verbosity=2)
