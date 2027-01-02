import hashlib,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/"scripts"/"preflight.py"
@unittest.skipUnless(shutil.which("git"),"requires Git")
class PreflightTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)/"repo";self.root.mkdir();self.git("init","-q")
 def git(self,*args):subprocess.run(["git","-C",str(self.root),*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 def write(self,name,data):
  target=self.root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
 def run_scan(self,root=None,*args):
  p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(root or self.root),*args],capture_output=True,text=True)
  return p,json.loads(p.stdout)
 def baseline(self):
  self.write("README.md",b"# Example\n");self.write("LICENSE",b"Example fixture license\n");self.write("tests/test_sample.py",b"def test_sample(): pass\n");self.git("add",".")
 def test_clean_deterministic_fixture(self):
  self.baseline();p,r=self.run_scan();p2,r2=self.run_scan();self.assertEqual(p.returncode,0);self.assertEqual(p.stdout,p2.stdout);self.assertEqual(r["findings"],[]);self.assertFalse(r["tests_executed"])
 def test_redaction_scope_large_incomplete(self):
  self.baseline();marker=b"synthetic-fixture-value-not-a-real-key";self.write(".env",b'password="'+marker+b'"\n');self.write("secret-name_"+marker.decode(),b"plain\n");self.write("large.bin",b"\0"*(1024*1024+1));self.git("add",".");self.write("untracked.txt",b'password="'+marker+b'"\n')
  p,r=self.run_scan(None,"--large-mib","1");self.assertEqual(p.returncode,2);self.assertNotIn(marker.decode(),p.stdout+p.stderr);k={f["kind"] for f in r["findings"]};self.assertTrue({"environment_file","credential_assignment_shape","large_tracked_file"}<=k)
  excluded=hashlib.sha256(b"untracked.txt").hexdigest()[:16];self.assertFalse(any(x.get("path_id")==excluded for x in r["findings"]))
 def test_example_filename(self):
  self.baseline();self.write(".env.example",b"PORT=3000\n");self.git("add",".env.example");p,r=self.run_scan();self.assertEqual(p.returncode,0)
 def test_missing_docs(self):
  self.write("app.py",b"print('hello')\n");self.git("add",".");p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertEqual({f["kind"] for f in r["findings"]},{"missing_root_readme","missing_root_license","no_conventional_test_filename_evidence"})
 def test_empty_docs(self):
  self.baseline();self.write("README.md",b"");self.write("LICENSE",b"");p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertTrue({"empty_root_readme","empty_root_license"}<={f["kind"] for f in r["findings"]})
 def test_whitespace_docs(self):
  self.baseline();self.write("README.md",b" \n\t");self.write("LICENSE",b"\xef\xbb\xbf \n");p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertTrue({"blank_root_readme","blank_root_license"}<={f["kind"] for f in r["findings"]})
 def test_separate_git_dir_rejected(self):
  separate=self.root.parent/"outside-meta";new=self.root.parent/"separate"
  subprocess.run(["git","init","-q","--separate-git-dir",str(separate),str(new)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  p,r=self.run_scan(new);self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"error")
 def test_external_git_include_rejected(self):
  self.baseline();outside=self.root.parent/"outside-config";outside.write_text("[core]\n bare = false\n")
  self.git("config","include.path",str(outside))
  p,r=self.run_scan();self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"error")
 def test_subdirectory_rejected(self):
  self.baseline();p,r=self.run_scan(self.root/"tests");self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"error")
 def test_missing_tracked_file_incomplete(self):
  self.baseline();(self.root/"README.md").unlink();p,r=self.run_scan();self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"incomplete")
 def test_symlink_excluded(self):
  self.baseline();outside=self.root.parent/"outside.txt";outside.write_bytes(b'password="synthetic-outside-value"\n')
  try:os.symlink(outside,self.root/"linked.txt")
  except (OSError,NotImplementedError):self.skipTest("symlink unavailable")
  self.git("add","linked.txt");p,r=self.run_scan();self.assertEqual(p.returncode,0);self.assertEqual(r["skipped"].get("symlink"),1);self.assertNotIn("synthetic-outside-value",p.stdout)
 def test_replaced_tracked_regular_by_symlink_fails_closed(self):
  self.baseline();self.write("inside.txt",b"safe\n");self.git("add","inside.txt");(self.root/"inside.txt").unlink();outside=self.root.parent/"outside.txt";outside.write_bytes(b'password="synthetic-scope-escape"\n')
  try:os.symlink(outside,self.root/"inside.txt")
  except OSError:self.skipTest("symlinks unavailable")
  p,r=self.run_scan();self.assertEqual(p.returncode,2);self.assertNotIn("synthetic-scope-escape",p.stdout);self.assertTrue(any(f["kind"]=="symlink_or_junction" for f in r["findings"]))
 def test_lfs_pointer_review(self):
  self.baseline();self.write("asset.bin",b"version https://git-lfs.github.com/spec/v1\noid sha256:"+b"0"*64+b"\nsize 2048\n");self.git("add","asset.bin");p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertTrue(any(f["kind"]=="lfs_pointer_review_required" for f in r["findings"]))
 def test_staged_blob_not_scanned(self):
  self.baseline();self.write("settings.txt",b'password="synthetic-only-staged"\n');self.git("add","settings.txt");self.write("settings.txt",b"safe current file\n");p,r=self.run_scan();self.assertEqual(p.returncode,0);self.assertNotIn("synthetic-only-staged",p.stdout)
  m=r["index_byte_match"];self.assertEqual(m["mismatched_regular_files"],1);self.assertEqual(m["mismatches"][0]["path_id"],hashlib.sha256(b"settings.txt").hexdigest()[:16])
  p,r=self.run_scan(None,"--require-index-match");self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"incomplete");self.assertNotIn("synthetic-only-staged",p.stdout+p.stderr)
 def test_strict_index_match_clean(self):
  self.baseline();p,r=self.run_scan(None,"--require-index-match");self.assertEqual(p.returncode,0);self.assertEqual(r["index_byte_match"]["checked_regular_files"],3);self.assertEqual(r["index_byte_match"]["mismatched_regular_files"],0)
 def test_strict_index_binary_mismatch(self):
  self.baseline();self.write("binary.bin",b"\0a");self.git("add","binary.bin");self.write("binary.bin",b"\0b")
  p,r=self.run_scan(None,"--require-index-match");self.assertEqual(p.returncode,2);self.assertEqual(r["index_byte_match"]["mismatched_regular_files"],1)
 def test_index_raw_bytes_intentionally_ignore_filters(self):
  self.baseline();self.write(".gitattributes",b"*.txt text eol=crlf\n");self.write("line.txt",b"hello\r\n");self.git("add",".")
  p,r=self.run_scan(None,"--require-index-match");self.assertEqual(p.returncode,2);self.assertEqual(r["index_byte_match"]["mismatched_regular_files"],1)

 def test_content_budget_incomplete(self):
  self.baseline();self.write("a.txt",b"x"*(700*1024));self.write("b.txt",b"y"*(700*1024));self.git("add",".");p,r=self.run_scan(None,"--total-mib","1");self.assertEqual(p.returncode,2);self.assertGreater(r["skipped"].get("total_content_limit",0),0)
 def test_pattern_redaction_multiline(self):
  self.baseline();val=b"fake-value-not-a-credential";self.write("sample.txt",b"line1\n-----BEGIN PRIVATE KEY-----\n"+val+b'\npassword="'+val+b'"\n');self.git("add",".");p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertNotIn(val.decode(),p.stdout);self.assertTrue({"private_key_marker","credential_assignment_shape"}<={x["kind"] for x in r["findings"]})
 def test_secret_line_after_newline_is_exact(self):
  self.baseline();marker=b"synthetic-not-a-real-credential";self.write("config.py",b'# innocuous\npassword = "'+marker+b'"\n');self.git("add","config.py")
  p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertNotIn(marker.decode(),p.stdout+p.stderr)
  finding=next(f for f in r["findings"] if f["kind"]=="credential_assignment_shape");self.assertEqual(finding["line"],2)
 def test_symlink_loop_root_fails_as_json(self):
  loop=self.root.parent/"loop"
  try:loop.symlink_to(loop)
  except (OSError,NotImplementedError):self.skipTest("symlink unavailable")
  p,r=self.run_scan(loop);self.assertEqual(p.returncode,2);self.assertEqual(r["status"],"error");self.assertNotIn("Traceback",p.stderr)
 def test_long_whitespace_near_miss_bounded(self):
  self.baseline();self.write("near-miss.txt",b"password"+b" "*100000+b"x\n");self.git("add","near-miss.txt")
  p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(self.root)],capture_output=True,text=True,timeout=5)
  self.assertEqual(p.returncode,0,p.stdout+p.stderr);self.assertEqual(json.loads(p.stdout)["findings"],[])
  marker=b"synthetic-secret-value"
  self.write("valid.txt",b'password  "  : "'+marker+b'"\n');self.git("add","valid.txt")
  p,r=self.run_scan();self.assertEqual(p.returncode,1);self.assertNotIn(marker.decode(),p.stdout+p.stderr)
  self.assertTrue(any(f["kind"]=="credential_assignment_shape" for f in r["findings"]))
if __name__=="__main__":unittest.main()
