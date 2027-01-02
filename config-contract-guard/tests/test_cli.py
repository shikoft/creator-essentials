"""Black-box integration tests; no network or real credentials."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/config_contract_guard.py"

class GuardTests(unittest.TestCase):
    def test_self_comparison_is_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "single.env"
            source.write_text("TOKEN=synthetic-placeholder\n", encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(source), str(source)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["reason"], "contract_and_target_same_file")
            self.assertNotIn("synthetic-placeholder", result.stdout)

    def test_hardlink_alias_is_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "contract.env"
            target = Path(tmp) / "target.env"
            source.write_text("TOKEN=synthetic-placeholder\n", encoding="utf-8")
            try:
                os.link(source, target)
            except OSError:
                self.skipTest("hardlinks not supported")
            result = subprocess.run([sys.executable, str(SCRIPT), str(source), str(target)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["reason"], "contract_and_target_same_file")

    def run_cli(self, contract, target, *args):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            c,t = base / "example.env",base / "target.env"
            for path, data in ((c,contract),(t,target)):
                if data is not None:
                    path.write_bytes(data if isinstance(data,bytes) else data.encode())
            run = subprocess.run([sys.executable,str(SCRIPT),str(c),str(t),*args],
                                 capture_output=True,text=True,encoding="utf-8")
            self.assertFalse(run.stderr, run.stderr)
            return run.returncode,json.loads(run.stdout),run.stdout

    def test_exact_keys_different_values(self):
        rc,r,out = self.run_cli("PUBLIC_API=example\nPORT=80", "PORT=1234\nPUBLIC_API=opaque-test-value")
        self.assertEqual((rc,r["status"]),(0,"pass"))
        self.assertNotIn("opaque-test-value",out)
        self.assertNotIn("1234",out)

    def test_missing_required(self):
        rc,r,_ = self.run_cli("A=x\nB=y","B=ok")
        self.assertEqual((rc,r["missing_required"]),(1,["A"]))

    def test_optional_missing(self):
        rc,r,_ = self.run_cli("A=x\nB=y","B=ok","--optional","A")
        self.assertEqual((rc,r["missing_required"]),(0,[]))

    def test_extra(self):
        rc,r,_ = self.run_cli("A=x","A=y\nZ=xyz")
        self.assertEqual((rc,r["extra_keys"]),(1,["Z"]))

    def test_extra_allowed(self):
        rc,r,_ = self.run_cli("A=x","A=y\nZ=xyz","--allow-extra")
        self.assertEqual((rc,r["extra_keys"]),(0,["Z"]))

    def test_blank_variants(self):
        rc,r,_ = self.run_cli("A=x\nB=x\nC=x\nD=x","A=\nB= '' #comment\nC= \"\"\nD= #comment")
        self.assertEqual((rc,r["empty_disallowed"]),(1,["A","B","C","D"]))

    def test_allow_empty(self):
        rc,r,_ = self.run_cli("A=x","A=","--allow-empty","A")
        self.assertEqual((rc,r["empty_disallowed"]),(0,[]))

    def test_optional_present_empty_fails(self):
        rc,r,_ = self.run_cli("A=x","A=","--optional","A")
        self.assertEqual((rc,r["empty_disallowed"]),(1,["A"]))

    def test_quote_hash_equals_literal(self):
        rc,r,_ = self.run_cli("A=x\nB=x\nC=x","A=\"#a=b\\\"z\" # note\nB=' # '\nC=a#b")
        self.assertEqual(rc,0)

    def test_bom_crlf_and_export(self):
        rc,r,_ = self.run_cli("A=x\nB=x","\ufeff# hi\r\nexport A = αβ\r\n B = wow\r\n")
        self.assertEqual(rc,0)

    def test_duplicate_target(self):
        rc,r,out = self.run_cli("A=x","A=private-value\nA=another-private-value")
        self.assertEqual((rc,r["target"]["duplicates"]),(2,[{"key":"A","first_line":1,"line":2}]))
        self.assertNotIn("private-value",out)

    def test_duplicate_contract(self):
        rc,r,_ = self.run_cli("A=x\nA=y","A=z")
        self.assertEqual(rc,2)
        self.assertEqual(len(r["contract"]["duplicates"]),1)

    def test_bad_assignment_no_leak(self):
        rc,r,out = self.run_cli("A=x","A=y\nPRIVATE TEST token-1234")
        self.assertEqual((rc,r["target"]["invalid"]),(2,[{"line":2,"reason":"invalid_assignment"}]))
        self.assertNotIn("token-1234",out)

    def test_unclosed_quote_no_leak(self):
        rc,r,out = self.run_cli("A=x",'A="password-123456')
        self.assertEqual((rc,r["target"]["invalid"][0]["reason"]),(2,"unclosed_quote"))
        self.assertNotIn("password-123456",out)

    def test_trailing_after_quote(self):
        rc,r,_ = self.run_cli("A=x","A='x'garbage")
        self.assertEqual((rc,r["target"]["invalid"][0]["reason"]),(2,"trailing_characters"))

    def test_null_byte(self):
        rc,r,_ = self.run_cli("A=x","A=x\x00y")
        self.assertEqual((rc,r["target"]["invalid"][0]["reason"]),(2,"invalid_assignment"))

    def test_invalid_utf8(self):
        rc,r,_ = self.run_cli("A=x",b"A=\xff")
        self.assertEqual((rc,r["reason"]),(2,"invalid_utf8"))

    def test_missing_file(self):
        rc,r,_ = self.run_cli(None,"A=x")
        self.assertEqual((rc,r["reason"],r["input"]),(2,"unreadable_file","contract"))

    def test_empty_contract(self):
        rc,r,_ = self.run_cli("# nothing","A=x")
        self.assertEqual((rc,r["reason"]),(2,"empty_contract"))

    def test_bad_policy(self):
        rc,r,_ = self.run_cli("A=x","A=x","--optional","BAD")
        self.assertEqual((rc,r["reason"]),(2,"unknown_or_invalid_policy_key"))

    def test_oversized(self):
        rc,r,_ = self.run_cli("A=x","A="+"x"*(2*1024*1024))
        self.assertEqual((rc,r["reason"]),(2,"file_too_large"))

    def test_deterministic_sort(self):
        rc,r,out = self.run_cli("B=x\nA=x","Z=x\nF=x")
        self.assertEqual((rc,r["missing_required"],r["extra_keys"]),(1,["A","B"],["F","Z"]))

    def test_no_shell_execution(self):
        rc,r,out = self.run_cli("A=x","A=$(echo secret-not-executed)")
        self.assertEqual(rc,0)
        self.assertNotIn("secret-not-executed",out)

    def test_unicode_inside_single_line_value(self):
        rc,r,_ = self.run_cli("A=x","A=a\u2028b")
        self.assertEqual(rc,0)

    def test_long_interior_whitespace_linear(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "example.env", Path(tmp) / "target.env"
            source.write_text("A=x")
            target.write_text("A=x" + " " * (1024 * 1024) + "z")
            run = subprocess.run([sys.executable, str(SCRIPT), str(source), str(target)],
                                 capture_output=True, text=True, timeout=5)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["status"], "pass")

    def test_directory_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            target = source / "target"
            target.write_text("{}",encoding="utf-8")
            run = subprocess.run([sys.executable,str(SCRIPT),str(source),str(target)],
                                 capture_output=True,text=True,encoding="utf-8",timeout=5)
            self.assertEqual(run.returncode,2)
            self.assertEqual(json.loads(run.stdout)["reason"],"unreadable_file")

if __name__=="__main__": unittest.main()
