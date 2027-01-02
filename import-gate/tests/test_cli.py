from pathlib import Path
import json
import subprocess
import tempfile
import sys
import unittest
import copy

SCRIPT=Path(__file__).resolve().parents[1]/"import_gate.py"
SCHEMA={"fields":{
    "id":{"type":"text","required":True,"max_length":8},
    "name":{"type":"text","required":True},
    "amount":{"type":"decimal","required":True,"scale":2},
    "day":{"type":"date","required":True},
    "email":{"type":"email"},
    "tier":{"type":"enum","values":["free","pro"],"required":True},
    "flag":{"type":"boolean","required":True},
    "count":{"type":"integer","required":True}},
    "unique_key":["id"]}
HEADER="id,name,amount,day,email,tier,flag,count\n"
VALID="001,Test,-2.5,2026-01-01,test@example.invalid,pro,true,-1\n"
class ImportGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.p=Path(self.tmp.name)
        self.infile,self.schema,self.existing=self.p/"new.csv",self.p/"schema.json",self.p/"old.csv"
    def tearDown(self):
        self.tmp.cleanup()
    def run_case(self, body, *args, code=0, schema=None, existing=None):
        self.infile.write_bytes(body if isinstance(body,bytes) else body.encode("utf-8"))
        schema=SCHEMA if schema is None else schema
        self.schema.write_text(schema if isinstance(schema,str) else json.dumps(schema),encoding="utf-8")
        cli=[sys.executable,str(SCRIPT),str(self.infile),str(self.schema),*args]
        if existing is not None:
            self.existing.write_text(existing,encoding="utf-8")
            cli.extend(["--existing-keys",str(self.existing)])
        before={x:x.read_bytes() for x in (self.infile,self.schema,self.existing) if x.exists()}
        out=subprocess.run(cli,capture_output=True,text=True,timeout=15)
        self.assertEqual(code,out.returncode,out.stderr+out.stdout)
        for path,data in before.items():
            self.assertEqual(data,path.read_bytes())
        return json.loads(out.stdout) if out.stdout else None
    def test_clean(self):
        d=self.run_case(HEADER+VALID)
        self.assertEqual(d["eligible_record_count"],1)
        self.assertFalse(d["existing_key_check_performed"])
    def test_duplicates_and_existing_redacted(self):
        d=self.run_case(HEADER+VALID+VALID+"002,Other,2,2026-01-01,,free,1,0\n",existing="id\n002\n",code=1)
        self.assertEqual(d["issue_counts"],{"duplicate_in_batch":1,"key_already_exists":1})
        self.assertEqual(d["quarantine_record_numbers"],[2,3,4])
        self.assertNotIn("Test",json.dumps(d))
        self.assertNotIn("002",json.dumps(d))
    def test_types_precisely_detected(self):
        d=self.run_case(HEADER+"001,,NaN,2026-02-30,bad,unknown,TRUE,1.2\n",code=1)
        self.assertEqual(set(d["issue_counts"]),{"required_empty","invalid_decimal","invalid_date","invalid_email_shape","unexpected_enum","invalid_boolean","invalid_integer"})
    def test_formula_prefixes_and_valid_negative(self):
        for value in ("=1+1","+CMD","-CMD","@SUM"," \t=1","\uff1d1","\tplain"," \tplain"):
            with self.subTest(value=value):
                d=self.run_case(HEADER+f'001,"{value}",-2.5,2026-01-01,,pro,true,-1\n',code=1)
                self.assertEqual(d["issue_counts"],{"formula_prefix":1})
        d=self.run_case(HEADER+'001,Test,=1,2026-01-01,,pro,true,0\n',code=1)
        self.assertIn("formula_prefix",d["issue_counts"])
    def test_control_and_precision(self):
        d=self.run_case(HEADER+"001,Test\x00,1.001,2026-01-01,,pro,true,0\n",code=1)
        self.assertEqual(d["issue_counts"],{"unsafe_control_character":1,"excess_decimal_places":1})
    def test_strict_schema_typo_and_duplicate(self):
        z=copy.deepcopy(SCHEMA); z["fields"]["id"]["require"]=True
        self.assertEqual(self.run_case(HEADER+VALID,schema=z,code=2)["issues"][0]["code"],"invalid_field_spec")
        text='{"fields":{},"fields":{},"unique_key":[]}'
        self.assertEqual(self.run_case(HEADER+VALID,schema=text,code=2)["issues"][0]["code"],"duplicate_schema_property")
    def test_schema_invalid_unique_types(self):
        z=copy.deepcopy(SCHEMA);z["fields"]["id"]["type"]="integer"
        self.assertEqual(self.run_case(HEADER+VALID,schema=z,code=2)["issues"][0]["code"],"unique_key_requires_distinct_required_text_fields")
    def test_header_order_and_wrong_shape(self):
        self.run_case("name,id,amount,day,email,tier,flag,count\nTest,001,-2.5,2026-01-01,,pro,1,0\n")
        self.assertEqual(self.run_case(HEADER+"001,Test\n",code=1)["issue_counts"],{"column_count_mismatch":1})
        for h,reason in (("id,id,amount,day,email,tier,flag,count\n","duplicate_header"),("id,name\n","header_schema_mismatch")):
            self.assertEqual(self.run_case(h,code=2)["issues"][0]["code"],reason)
    def test_bom_semicolon_unicode(self):
        z=copy.deepcopy(SCHEMA)
        body="\ufeff"+HEADER.replace(",",";")+"0001;Nguyễn Văn A;2.00;2026-01-01;;free;false;0\n"
        self.assertEqual(self.run_case(body,"--delimiter","semicolon",schema=z)["eligible_record_count"],1)
    def test_existing_is_not_trusted_when_invalid(self):
        for old,reason in (("id\n001\n001\n","duplicate_existing_keys"),("id\n=1\n","invalid_existing_key_record"),("wrong\n001\n","header_schema_mismatch")):
            with self.subTest(old=old):
                d=self.run_case(HEADER+VALID,existing=old,code=2)
                self.assertEqual(d["issues"][0]["code"],reason)
                self.assertNotIn("eligible_record_count",d)
    def test_composite_key_and_no_false_positive(self):
        z=copy.deepcopy(SCHEMA);z["unique_key"]=["id","name"]
        s=HEADER+VALID+"001,Another,-2.5,2026-01-01,,pro,true,-1\n"
        d=self.run_case(s,schema=z,existing="name,id\nTest,009\n")
        self.assertEqual(d["eligible_record_count"],2)
    def test_malformed_utf8_quote_empty(self):
        for body,reason in ((b"\xff","invalid_utf8"),(HEADER+'"oops\n',"malformed_csv"),(HEADER,"input_has_no_records")):
            self.assertEqual(self.run_case(body,code=2)["issues"][0]["code"],reason)
    def test_leading_zeros_and_case_sensitive(self):
        s=HEADER+VALID+"1,Test,-2.5,2026-01-01,,pro,true,-1\n"
        self.assertEqual(self.run_case(s,existing="id\n0001\n")["eligible_record_count"],2)
    def test_existing_output_collision(self):
        self.run_case(HEADER+VALID,"--output",str(self.infile),code=2)
        report=self.p/"r.json"
        self.run_case(HEADER+VALID,"--output",str(report))
        old=report.read_bytes()
        self.run_case(HEADER+VALID,"--output",str(report),code=2)
        self.assertEqual(report.read_bytes(),old)
    def test_row_limit(self):
        d=self.run_case(HEADER+VALID*100001,code=2)
        self.assertEqual(d["issues"][0]["code"],"input_exceeds_100000_records")
    def test_schema_parser_handles_huge_numeric_and_nonfinite(self):
        text = '{"fields":{"id":{"type":"text","max_length":' + "9" * 4500 + '}}}'
        self.assertEqual(self.run_case(HEADER+VALID,schema=text,code=2)["issues"][0]["code"],"malformed_schema_json")
        text = '{"fields":{"id":{"type":"text","max_length":NaN}}}'
        self.assertEqual(self.run_case(HEADER+VALID,schema=text,code=2)["issues"][0]["code"],"nonfinite_schema_number")
    def test_unicode_space_before_tab(self):
        d=self.run_case(HEADER+'001,"\u00a0\tplain",1,2026-01-01,,pro,true,1\n',code=1)
        self.assertEqual(d["issue_counts"],{"formula_prefix":1})
        d=self.run_case(HEADER+'001,Test,"\u00a0\t1",2026-01-01,,pro,true,1\n',code=1)
        self.assertEqual(d["issue_counts"],{"formula_prefix":1})
    def test_mass_findings_truncated_but_counts_and_quarantine_exact(self):
        schema={"fields":{"text":{"type":"text","required":True}}}
        n=10_005
        d=self.run_case("text\n"+'""\n'*n,schema=schema,code=1)
        self.assertEqual((d["total_records"],d["blocked_record_count"],d["eligible_record_count"]),(n,n,0))
        self.assertEqual(d["issue_counts"],{"required_empty":n})
        self.assertEqual(d["reported_issue_count"],10_000)
        self.assertTrue(d["issues_truncated"])
        self.assertEqual(d["quarantine_record_numbers"],list(range(2,n+2)))
    def test_long_field_names_cannot_amplify_report(self):
        field="x"*300_000
        schema={"fields":{field:{"type":"text","required":True}}}
        d=self.run_case(field+"\n"+'""\n'*10,schema=schema,code=1)
        self.assertEqual(d["issue_counts"],{"required_empty":10})
        self.assertEqual(d["reported_issue_count"],3)
        self.assertTrue(d["issues_truncated"])
        self.assertEqual(d["quarantine_record_numbers"],list(range(2,12)))
    def test_malformed_last_record_does_not_publish_partial_eligibility(self):
        d=self.run_case(HEADER+VALID+'001,"broken',code=2)
        self.assertNotIn("eligible_record_count",d)
        self.assertEqual(d["issues"][0]["code"],"malformed_csv")
    def test_stray_quotes_invalid_both_inputs_and_valid_escaped_multiline(self):
        invalid=HEADER+VALID+'002,Bad"Quote,1,2026-01-01,,pro,true,0\n'
        d=self.run_case(invalid,code=2)
        self.assertEqual(d["issues"],[{"source":"incoming","code":"malformed_csv"}])
        self.assertNotIn("eligible_record_count",d)
        d=self.run_case(HEADER+VALID,existing='id\nA"B\n',code=2)
        self.assertEqual(d["issues"],[{"source":"existing","code":"malformed_csv"}])
        self.assertNotIn("eligible_record_count",d)
        d=self.run_case(HEADER+'001,"valid ""quote""\nmultiline",1,2026-01-01,,pro,true,0\n')
        self.assertEqual(d["eligible_record_count"],1)
        d=self.run_case(HEADER+VALID,existing='id\n"A""B"\n')
        self.assertEqual(d["eligible_record_count"],1)
    def test_email_shape_dot_heavy_and_enum_choices(self):
        schema={"fields":{"email":{"type":"email","required":True}}}
        # The former regex could spend seconds backtracking on this input.
        email="x@"+"a."*100_000+"@y"
        d=self.run_case("email\n"+email+"\n",schema=schema,code=1)
        self.assertEqual(d["issue_counts"],{"invalid_email_shape":1})
        for email in ("a@a.b","a@.a.b","a@a..b","é@例.域"):
            self.assertEqual(self.run_case("email\n"+email+"\n",schema=schema)["eligible_record_count"],1)
        for email in ("a@.b","a@b.","a@x.y@z","a b@x.y"):
            self.assertEqual(self.run_case("email\n"+email+"\n",schema=schema,code=1)["issue_counts"],{"invalid_email_shape":1})
        schema={"fields":{"tier":{"type":"enum","values":["v"+str(i) for i in range(10_000)]}}}
        d=self.run_case("tier\nv9999\n",schema=schema)
        self.assertEqual(d["eligible_record_count"],1)
    def test_repeat_deterministic(self):
        self.assertEqual(self.run_case(HEADER+VALID),self.run_case(HEADER+VALID))
if __name__=="__main__":
    unittest.main()
