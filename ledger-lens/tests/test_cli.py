import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "ledger_lens.py"
HEADER = "reference,amount,date\n"

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name)
        self.left, self.right = self.p/"l.csv", self.p/"r.csv"
    def tearDown(self):
        self.tmp.cleanup()
    def run_case(self, left, right, *args, code=0):
        for path, body in ((self.left,left),(self.right,right)):
            path.write_bytes(body if isinstance(body,bytes) else body.encode("utf-8"))
        before = [x.read_bytes() for x in (self.left,self.right)]
        p = subprocess.run([sys.executable,str(SCRIPT),str(self.left),str(self.right),*args],capture_output=True,text=True)
        self.assertEqual(p.returncode,code,p.stderr+p.stdout)
        self.assertEqual(before,[x.read_bytes() for x in (self.left,self.right)])
        return json.loads(p.stdout) if p.stdout else None
    def test_clean_exact_signed_and_zero(self):
        s=HEADER+"00A,+0.10,2026-01-01\nA,-0.10,2026-01-01\nB,0.00,2026-01-01\n"
        d=self.run_case(s,s)
        self.assertEqual(d["summary"]["left_total_minor_units"],"0")
        self.assertEqual(d["summary"]["group_counts"],{"matched":3})
    def test_amount_date_and_missing(self):
        a=HEADER+"A,100.01,2026-01-01\nB,2,2026-01-01\nC,-1,2026-01-01\n"
        b=HEADER+"A,100,2026-01-03\nB,2.01,2026-01-01\nD,-2,2026-01-01\n"
        d=self.run_case(a,b,code=1)
        self.assertEqual(d["summary"]["group_counts"],{"amount_and_date_mismatch":1,"amount_mismatch":1,"left_only":1,"right_only":1})
        self.assertEqual(d["summary"]["gap_minor_units"],"100")
        self.assertTrue(d["summary"]["conservation_verified"])
        self.assertEqual(sum(map(int,d["summary"]["gap_contributions_minor_units"].values())),100)
    def test_date_tolerance(self):
        a=HEADER+"A,0,2026-01-01\n"; b=HEADER+"A,0,2026-01-02\n"
        self.assertEqual(self.run_case(a,b,code=1)["groups"][0]["status"],"date_mismatch")
        self.assertEqual(self.run_case(a,b,"--date-window","1")["groups"][0]["status"],"matched")
    def test_duplicate_is_not_matched_even_same_total(self):
        a=HEADER+"A,10,2026-01-01\nA,20,2026-01-01\n"
        b=HEADER+"A,30,2026-01-01\n"
        d=self.run_case(a,b,code=1)
        self.assertEqual(d["groups"][0]["status"],"ambiguous_duplicate")
        self.assertEqual(d["groups"][0]["left_records"],[2,3])
        self.assertEqual(d["summary"]["gap_minor_units"],"0")
    def test_case_sensitive_and_leading_zeros(self):
        a=HEADER+"a,1,2026-01-01\n001,1,2026-01-01\n"
        b=HEADER+"A,1,2026-01-01\n1,1,2026-01-01\n"
        self.assertEqual(self.run_case(a,b,code=1)["summary"]["group_counts"],{"left_only":2,"right_only":2})
    def test_vnd_bom_mapping_semicolon(self):
        a="\ufeffMã;Tiền;Ngày\nA;999999999999999999;2026-01-01\n"
        b=HEADER+"A,999999999999999999,2026-01-01\n"
        d=self.run_case(a,b,"--scale","0","--left-key","Mã","--left-amount","Tiền","--left-date","Ngày","--left-delimiter","semicolon")
        self.assertEqual(d["summary"]["left_total_minor_units"],"999999999999999999")
    def test_invalid_precision_and_numbers(self):
        valid=HEADER+"K,1,2026-01-01\n"
        for amount in ("1.001","NaN","Infinity","1e3","1,000","--1","1."):
            with self.subTest(amount=amount):
                a=HEADER+f'K,"{amount}",2026-01-01\n'
                d=self.run_case(a,valid,code=2)
                self.assertNotIn("summary",d)
                self.assertIn(d["errors"][0]["code"],("invalid_amount","excess_decimal_places"))
    def test_invalid_date(self):
        a=HEADER+"K,1,2026-02-30\n"; b=HEADER+"K,1,2026-02-28\n"
        self.assertEqual(self.run_case(a,b,code=2)["errors"][0]["code"],"invalid_date")
    def test_stray_quotes_rejected_in_key_and_ignored_columns(self):
        valid=HEADER+"K,1,2026-01-01\n"
        for malformed in (HEADER+'K"K,1,2026-01-01\n',
                          'reference,amount,date,memo\nK,1,2026-01-01,ab"cd\n',
                          'reference,amount,date,memo\nK,1,2026-01-01,"multiline\nend",x"\n'):
            d=self.run_case(malformed,valid,code=2)
            self.assertEqual(d["errors"][0]["code"],"malformed_csv")
            self.assertNotIn("summary",d)
        quoted='reference,amount,date,memo\n"K""K",1,2026-01-01,"a\nb""c"\n'
        self.assertEqual(self.run_case(quoted,quoted)["status"],"clean")
    def test_invalid_shape_headers_encoding(self):
        b=HEADER+"K,1,2026-01-01\n"
        cases=[("reference,reference,date\nK,1,2026-01-01\n","duplicate_header"),
               ("reference,amount,date\nK,1\n","column_count_mismatch"),
               ("name,amount,date\nK,1,2026-01-01\n","missing_required_column"),
               (HEADER,"input_has_no_records"),
               (b"\xff","invalid_utf8"),
               (HEADER+'"K,1,2026-01-01\n',"malformed_csv")]
        for a, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(self.run_case(a,b,code=2)["errors"][0]["code"],expected)
    def test_redaction_and_opt_in(self):
        s=HEADER+"=SENSITIVE,1,2026-01-01\n"
        d=self.run_case(s,s)
        self.assertNotIn("SENSITIVE",json.dumps(d))
        d=self.run_case(s,s,"--include-keys")
        self.assertEqual(d["groups"][0]["key"],"=SENSITIVE")
    def test_output_collision_and_input_immutable(self):
        s=HEADER+"K,1,2026-01-01\n"
        self.run_case(s,s,"--output",str(self.left),code=2)
        out=self.p/"report.json"
        self.run_case(s,s,"--output",str(out))
        original=out.read_bytes()
        self.run_case(s,s,"--output",str(out),code=2)
        self.assertEqual(out.read_bytes(),original)
    def test_nul_and_key_control(self):
        b=HEADER+"A,1,2026-01-01\n"
        for key in ("A\x00","\tA"):
            a=HEADER+key+",1,2026-01-01\n"
            self.assertEqual(self.run_case(a,b,code=2)["errors"][0]["code"],"invalid_key")
    def test_row_limit(self):
        a=HEADER+"A,1,2026-01-01\n"*100001
        b=HEADER+"A,1,2026-01-01\n"
        self.assertEqual(self.run_case(a,b,code=2)["errors"][0]["code"],"input_exceeds_100000_records")
    def test_deterministic_report(self):
        s=HEADER+"Z,1,2026-01-01\nA,2,2026-01-02\n"
        self.assertEqual(self.run_case(s,s),self.run_case(s,s))

if __name__ == "__main__":
    unittest.main()
