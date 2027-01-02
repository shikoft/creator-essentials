"""Black-box integration tests using synthetic snapshots only."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/api_snapshot_diff.py"

class SnapshotTests(unittest.TestCase):
    def run_cli(self,before,after,*args):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            a,b = base / "baseline.json",base / "candidate.json"
            for path, data in ((a,before),(b,after)):
                if data is not None:
                    path.write_bytes(data if isinstance(data,bytes) else data.encode())
            run = subprocess.run([sys.executable,str(SCRIPT),str(a),str(b),*args],
                                 capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(run.stderr,"")
            return run.returncode,json.loads(run.stdout),run.stdout

    def test_identical(self):
        rc,r,_ = self.run_cli('{"id":1,"data":[{"done":true}]}','{"data":[{"done":true}],"id":1}')
        self.assertEqual((rc,r["difference_count"]),(0,0))

    def test_shape_ignores_scalar_changes(self):
        rc,r,_ = self.run_cli('{"id":1,"name":"first"}','{"id":2,"name":"second"}')
        self.assertEqual((rc,r["difference_count"]),(0,0))

    def test_value_mode_redacted(self):
        rc,r,out = self.run_cli('{"email":"private-a@example.invalid"}','{"email":"private-b@example.invalid"}',"--mode","values")
        self.assertEqual((rc,r["differences"][0]["kind"]),(1,"value_changed"))
        self.assertNotIn("private-a",out); self.assertNotIn("private-b",out)

    def test_added_field(self):
        rc,r,_ = self.run_cli('{"a":1}','{"a":2,"b":true}')
        self.assertEqual((rc,r["differences"][0]["kind"]),(1,"field_added"))

    def test_allow_added_field(self):
        rc,r,_ = self.run_cli('{}','{"b":true}',"--allow-added-fields")
        self.assertEqual((rc,r["difference_count"],r["breaking_count"]),(0,1,0))

    def test_removal_still_breaking(self):
        rc,r,_ = self.run_cli('{"a":1}','{"b":true}',"--allow-added-fields")
        self.assertEqual((rc,r["breaking_count"]),(1,1))

    def test_bool_number_distinct(self):
        rc,r,_ = self.run_cli('{"x":true}','{"x":1}')
        self.assertEqual((rc,r["differences"][0]["before_type"],r["differences"][0]["after_type"]),(1,"boolean","number"))

    def test_root_type_change(self):
        rc,r,_ = self.run_cli('null','[]')
        self.assertEqual((rc,r["differences"][0]["path"]),(1,""))

    def test_array_length_change(self):
        rc,r,_ = self.run_cli('[1,2]','[3]')
        self.assertEqual((rc,r["differences"][0]["kind"],r["differences"][0]["before_length"]),(1,"array_length_changed",2))

    def test_array_positional(self):
        rc,r,_ = self.run_cli('[1,"x"]','["x",1]')
        self.assertEqual((rc,[d["path"] for d in r["differences"]]),(1,["/0","/1"]))

    def test_pointer_escape(self):
        rc,r,_ = self.run_cli('{"a/b":{"~k":1}}','{"a/b":{"~k":2}}',"--mode","values")
        self.assertEqual((rc,r["differences"][0]["path"]),(1,"/a~1b/~0k"))

    def test_ignore_pointer_nested(self):
        rc,r,_ = self.run_cli('{"a/b":{"~k":1},"data":[1]}','{"a/b":{"~k":"now"},"data":[2]}',"--mode","values","--ignore","/a~1b/~0k","--ignore","/data/0")
        self.assertEqual((rc,r["difference_count"]),(0,0))

    def test_ignore_added_field(self):
        rc,r,_ = self.run_cli('{}','{"request_id":"x"}',"--ignore","/request_id")
        self.assertEqual(rc,0)

    def test_wrong_ignore_rejected(self):
        rc,r,_ = self.run_cli('{"a":1}','{"a":2}',"--ignore","/b")
        self.assertEqual((rc,r["reason"]),(2,"ignore_pointer_not_found"))

    def test_invalid_ignore_escapes(self):
        rc,r,_ = self.run_cli('{}','{}',"--ignore","/~9")
        self.assertEqual((rc,r["reason"]),(2,"invalid_ignore_pointer"))

    def test_root_ignore_rejected(self):
        rc,r,_ = self.run_cli('{}','{}',"--ignore","")
        self.assertEqual((rc,r["reason"]),(2,"invalid_ignore_pointer"))

    def test_decimal_precision(self):
        rc,r,_ = self.run_cli('{"x":12345678901234567890.0000000001}','{"x":12345678901234567890.0000000002}',"--mode","values")
        self.assertEqual((rc,r["difference_count"]),(1,1))

    def test_equivalent_number_representations(self):
        rc,r,_ = self.run_cli('1.000','1e0',"--mode","values")
        self.assertEqual(rc,0)

    def test_duplicate_key_rejected_redacted(self):
        rc,r,out = self.run_cli('{"secret-key":1,"secret-key":2}','{}')
        self.assertEqual((rc,r["reason"]),(2,"duplicate_object_key"))
        self.assertNotIn("secret-key",out)

    def test_non_finite_number(self):
        rc,r,_ = self.run_cli('{"x":NaN}','{}')
        self.assertEqual((rc,r["reason"]),(2,"non_finite_number"))

    def test_invalid_json(self):
        rc,r,out = self.run_cli('{"x":secret-invalid-value}','{}')
        self.assertEqual((rc,r["reason"]),(2,"invalid_json"))
        self.assertNotIn("secret-invalid-value",out)

    def test_invalid_utf8(self):
        rc,r,_ = self.run_cli(b'\xff','{}')
        self.assertEqual((rc,r["reason"]),(2,"invalid_utf8"))

    def test_missing_file(self):
        rc,r,_ = self.run_cli('{}',None)
        self.assertEqual((rc,r["reason"],r["input"]),(2,"unreadable_file","candidate"))

    def test_max_depth(self):
        rc,r,_ = self.run_cli("["*102+"0"+"]"*102,'{}')
        self.assertEqual((rc,r["reason"]),(2,"maximum_depth_exceeded"))

    def test_size_limit(self):
        rc,r,_ = self.run_cli('"'+('x'*(8*1024*1024))+'"','{}')
        self.assertEqual((rc,r["reason"]),(2,"file_too_large"))

    def test_truncation_counts_all_breaks(self):
        rc,r,_ = self.run_cli('{"b":1,"a":true,"c":"z"}','{}',"--max-results","1")
        self.assertEqual((rc,r["breaking_count"],r["reported_count"],r["truncated"],r["differences"][0]["path"]),(1,3,1,True,"/a"))

    def test_long_shared_path_report_is_bounded(self):
        k = "x" * 300_000
        before = json.dumps({k: [1] * 10})
        after = json.dumps({k: [2] * 10})
        rc,r,out = self.run_cli(before,after,"--mode","values")
        self.assertEqual((rc,r["difference_count"],r["breaking_count"],r["reported_count"]),(1,10,10,3))
        self.assertTrue(r["path_budget_exhausted"])
        self.assertTrue(r["truncated"])
        self.assertLess(len(out),1_100_000)

    def test_limit_invalid(self):
        rc,r,_ = self.run_cli('{}','{}',"--max-results","0")
        self.assertEqual((rc,r["reason"]),(2,"max_results_out_of_range"))

    def test_unicode_and_bom(self):
        rc,r,_ = self.run_cli('\ufeff{"キー":"Việt"}','{"キー":"Việt"}',"--mode","values")
        self.assertEqual(rc,0)

    def test_array_ignore_does_not_hide_length_change(self):
        rc,r,_ = self.run_cli('[1,2]','[1]',"--ignore","/1")
        self.assertEqual((rc,r["differences"][0]["kind"]),(1,"array_length_changed"))

    def test_deterministic_order(self):
        rc,r,out = self.run_cli('{"z":"abc","a":1,"b":false}','{"z":null,"k":1}')
        self.assertEqual((rc,[d["path"] for d in r["differences"]]),(1,["/a","/b","/k","/z"]))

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
