"""CLI format/encoding/privacy regressions and interval sweep oracle."""
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "subtitle_qa.py"
sys.path.insert(0, str(SCRIPT.parent))
from ass_qa import ass_time, inspect_ass, MAX_DIALOGUES

FORMAT = "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
HEAD = "[Script Info]\nTitle: Synthetic fixture\n[V4+ Styles]\nStyle: Other,ignored\n[Events]\n" + FORMAT + "\n"


def event(a="0:00:00.00", b="0:00:01.00", layer=0, style="Default", body="Private dialogue fixture"):
    return f"Dialogue: {layer},{a},{b},{style},,0,0,0,,{body}\n"


class ASSAudit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.file = self.root / "phụ đề.ass"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, content=None, *args, fname=None, encoding="utf-8", json_mode=True, legacy=False):
        p = fname or self.file
        if content is not None:
            p.write_bytes(content if isinstance(content,bytes) else content.encode(encoding))
        flags = [sys.executable,str(SCRIPT),str(p),*map(str,args)]
        if json_mode:
            flags.append("--json")
        env = dict(os.environ)
        if legacy:
            env.update(PYTHONUTF8="0",PYTHONIOENCODING="cp1252")
        before = p.read_bytes() if p.exists() else None
        proc = subprocess.run(flags,capture_output=True,env=env)
        self.assertEqual(before,p.read_bytes() if p.exists() else None)
        stdout = proc.stdout.decode("utf-8",errors="strict")
        stderr = proc.stderr.decode("utf-8",errors="strict")
        return proc.returncode, json.loads(stdout) if json_mode and stdout else stdout, stderr

    def report(self, content, *args, **kwargs):
        rc, result, stderr = self.run_cli(content,*args,**kwargs)
        self.assertFalse(stderr)
        self.assertEqual(len(result),1)
        return rc,result[0]

    def test_valid_utf8_bom_crlf_and_commas(self):
        body = r"{\pos(1,2)}Xin chào, bạn!\NSecond"
        data = (HEAD+event(body=body)).replace("\n","\r\n").encode("utf-8-sig")
        rc,r=self.report(data)
        self.assertEqual((rc,r["valid_dialogues"],r["errors"],r["warnings"]),(0,1,0,0))
        self.assertNotIn("Xin chào",json.dumps(r,ensure_ascii=False))

    def test_dynamic_format_reordered_and_case(self):
        data = "[eVenTs]\nFoRmAt: STYLE, END, Extra, START, LAYER, TEXT\nDiAlOgUe: D,0:00:02.01,x,0:00:01.00,-2,Hello,there\n"
        rc,r=self.report(data)
        self.assertEqual((rc,r["valid_dialogues"],r["lanes"][0]["layer"]),(0,1,-2))

    def test_format_changes_inside_section(self):
        data=HEAD+event()+ "Format: Text,Start,End,Layer,Style\n"+event()+FORMAT+"\n"+event(a="0:00:01.00",b="0:00:02.00")
        rc,r=self.report(data)
        self.assertEqual((rc,r["cues"],r["valid_dialogues"]),(1,3,2))
        self.assertEqual([x["code"] for x in r["issues"]],["format","missing-format"])

    def test_multiple_events_sections_reset_format(self):
        rc,r=self.report(HEAD+event()+"[Fonts]\nDialogue: ignored\n[Events]\n"+event())
        self.assertEqual((rc,r["cues"],r["valid_dialogues"]),(1,2,1))
        self.assertEqual(r["issues"][0]["code"],"missing-format")

    def test_no_events_section(self):
        rc,r=self.report("[Script Info]\n"+event())
        self.assertEqual(rc,1)
        self.assertEqual({i["code"] for i in r["issues"]},{"events","empty"})

    def test_comments_and_other_records_are_not_dialogue(self):
        rc,r=self.report(HEAD+"Comment: intentionally invalid, ignored\nPicture: x\n"+event())
        self.assertEqual((rc,r["comments_ignored"],r["other_event_records_ignored"],r["valid_dialogues"]),(0,1,1,1))

    def test_comment_only_is_no_dialogue(self):
        rc,r=self.report(HEAD+"Comment: anything\n")
        self.assertEqual((rc,r["cues"],r["comments_ignored"]),(1,0,1))

    def test_timestamp_centiseconds_exact(self):
        self.assertEqual(ass_time(" 0:00:00.01 "),10)
        self.assertEqual(ass_time("999:59:59.99"),3599999990)
        for value in ("0:00:00.1","0:00:00.100","0:60:00.00","0:00:60.00","1000:00:00.00","-1:00:00.00","00:1:00.00","0:00:00,00","０:00:00.00"):
            with self.subTest(value=value):
                self.assertIsNone(ass_time(value))

    def test_bad_timestamp_and_duration(self):
        rc,r=self.report(HEAD+event(a="0:00:00.123")+event(a="0:00:02.00",b="0:00:01.00")+event(a="0:00:01.00",b="0:00:01.00"))
        self.assertEqual((rc,r["errors"],r["valid_dialogues"]),(1,3,0))
        self.assertEqual([i["code"] for i in r["issues"]],["timestamp","duration","duration"])

    def test_missing_duplicate_text_not_final_and_nul_format(self):
        for row in ("Format: Layer,Start,End,Text","Format: Layer,Start,End,Style,Style,Text","Format: Text,Layer,Start,End,Style","Format: Layer,Start,End,Style,Other\x00,Text"):
            with self.subTest(row=row):
                rc,r=self.report("[Events]\n"+row+"\n"+event())
                self.assertEqual(rc,1)
                self.assertIn("format",[i["code"] for i in r["issues"]])

    def test_bad_fields_layer_style_and_nul(self):
        data=HEAD+"Dialogue: 0,0:00:00.00\n"+event(layer="oops")+event(layer=2**31)+event(style=" ")+event(body="null\x00")
        rc,r=self.report(data)
        self.assertEqual((rc,r["errors"],r["valid_dialogues"]),(1,5,0))
        self.assertEqual([i["code"] for i in r["issues"]],["fields","layer","layer","style","fields"])

    def test_empty_text_is_review_warning_not_error(self):
        rc,r=self.report(HEAD+event(body=""))
        self.assertEqual((rc,r["warnings"]),(0,1))
        self.assertEqual(r["issues"][0]["code"],"empty-text")

    def test_nested_same_lane_and_touching_boundary(self):
        data=HEAD+event(b="0:00:10.00")+event(a="0:00:01.00",b="0:00:02.00")+event(a="0:00:03.00",b="0:00:04.00")+event(a="0:00:10.00",b="0:00:11.00")
        rc,r=self.report(data)
        self.assertEqual(rc,0)
        self.assertEqual([i["cue"] for i in r["issues"] if i["code"]=="overlap-same-lane"],[2,3])
        self.assertEqual(r["overlap_summary"]["same_lane_overlap_cues"],2)

    def test_simultaneous_ties_and_cross_lane_not_warning(self):
        data=HEAD+event()+event(style="Translation")+event(layer=1)+event()
        rc,r=self.report(data)
        self.assertEqual((rc,r["warnings"]),(0,1))
        self.assertEqual(r["overlap_summary"],dict(same_lane_overlap_cues=1,same_layer_other_style_overlap_cues=2,other_layer_overlap_cues=2))
        self.assertEqual(len(r["lanes"]),3)
        self.assertIn("Cross-lane concurrency is not a defect",r["scope"])

    def test_layer_difference_only_is_not_a_warning(self):
        rc,r=self.report(HEAD+event()+event(layer=1))
        self.assertEqual((rc,r["errors"],r["warnings"]),(0,0,0))
        self.assertEqual(r["overlap_summary"]["other_layer_overlap_cues"],1)

    def test_style_difference_only_is_not_a_warning(self):
        rc,r=self.report(HEAD+event()+event(style="Notes"))
        self.assertEqual((rc,r["errors"],r["warnings"]),(0,0,0))
        self.assertEqual(r["overlap_summary"]["same_layer_other_style_overlap_cues"],1)

    def test_order_is_lane_scoped_and_line_position(self):
        data=HEAD+event(a="0:00:04.00",b="0:00:05.00")+event()+event(layer=1,a="0:00:00.00",b="0:00:00.10")
        rc,r=self.report(data)
        warnings=[i for i in r["issues"] if i["code"]=="order"]
        self.assertEqual((rc,len(warnings),warnings[0]["cue"],warnings[0]["line"]),(0,1,2,8))

    def test_gap_uses_global_union_and_threshold(self):
        data=HEAD+event(b="0:00:10.00")+event(layer=1,a="0:00:02.00",b="0:00:03.00")+event(a="0:00:13.00",b="0:00:14.00")+event(a="0:00:17.01",b="0:00:18.00")
        rc,r=self.report(data)
        self.assertEqual(rc,0)
        self.assertEqual([i["cue"] for i in r["issues"] if i["code"]=="gap"],[4])
        rc,r=self.report(data,"--gap-ms",4000)
        self.assertFalse(any(i["code"]=="gap" for i in r["issues"]))

    def test_cross_lanes_report_only_and_no_cps(self):
        rc,r=self.report(HEAD+event(body="Very long text "+r"{\p1}m 1 2 l 5 5"*100),"--cps",1)
        self.assertEqual((rc,r["warnings"]),(0,0))
        self.assertIn("wrapping",r["scope"])

    def test_unicode_line_separator_is_not_physical_ass_newline(self):
        rc,r=self.report(HEAD+event(body="Line one\u2028line two, still one cue"))
        self.assertEqual((rc,r["valid_dialogues"],r["other_event_records_ignored"]),(0,1,0))

    def test_missing_format_and_unsupported_ssa_marked(self):
        for data in ("[Events]\n"+event(), "[Events]\nFormat: Marked,Start,End,Style,Text\nDialogue: Marked=0,0:00:00.00,0:00:01.00,Default,x"):
            rc,r=self.report(data)
            self.assertEqual(rc,1)
            self.assertIn("missing-format",[i["code"] for i in r["issues"]])

    def test_invalid_encoding_and_size_limit(self):
        rc,r=self.report(b"\xc3\x28")
        self.assertEqual(rc,2);self.assertIn("io_error",r)
        rc,r=self.report(b"x"*10_000_001)
        self.assertEqual(rc,2);self.assertIn("10 MB",r["io_error"])

    def test_ass_shift_refused_before_creating_output(self):
        out=self.root/"shifted.srt"
        rc,result,stderr=self.run_cli(HEAD+event(),"--shift-ms",100,"--output",out)
        self.assertEqual(rc,2);self.assertFalse(out.exists());self.assertIn("ASS is audit-only",stderr)

    def test_uppercase_suffix_and_explicit_format(self):
        rc,r=self.report(HEAD+event(),fname=self.root/"X.ASS")
        self.assertEqual((rc,r["format"]),(0,"ass"))
        rc,r=self.report(HEAD+event(),"--format","ass",fname=self.root/"events.txt")
        self.assertEqual((rc,r["format"]),(0,"ass"))

    def test_mixed_srt_ass_cli_keeps_srt_schema(self):
        ass=self.file;ass.write_text(HEAD+event(),encoding="utf-8")
        srt=self.root/"x.srt";srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n",encoding="utf-8")
        rc,result,stderr=self.run_cli(None,srt)
        self.assertEqual(rc,0);self.assertFalse(stderr)
        self.assertEqual(result[0]["format"],"ass")
        self.assertEqual(set(result[1]),{"cues","errors","warnings","issues","file"})

    def test_legacy_codepage_output_and_privacy(self):
        rc,stdout,stderr=self.run_cli(HEAD+event(style="Việt",body="SECRET_DIALOGUE"),json_mode=False,legacy=True)
        self.assertEqual(rc,0);self.assertFalse(stderr);self.assertIn("phụ đề.ass",stdout);self.assertIn("Việt",stdout);self.assertNotIn("SECRET_DIALOGUE",stdout)

    def test_record_limit_marks_partial(self):
        # Patch only the test process's module constant to exercise limit
        # without constructing an excessive user-facing fixture.
        import ass_qa
        old=ass_qa.MAX_DIALOGUES
        try:
            ass_qa.MAX_DIALOGUES=2
            r=inspect_ass(HEAD+event()*3)
            self.assertTrue(r["partial"]);self.assertEqual(r["cues"],2)
            self.assertIn("limit",[i["code"] for i in r["issues"]])
        finally:
            ass_qa.MAX_DIALOGUES=old

    def test_randomized_overlap_oracle(self):
        rng=random.Random(1937)
        for _ in range(50):
            rows=[]
            for n in range(30):
                a=rng.randrange(0,200)
                b=a+rng.randrange(1,60)
                layer=rng.randrange(-1,3)
                style=rng.choice(["D","T","S"])
                rows.append((a,b,n,layer,style))
            def stamp(cs):
                return f"0:00:{cs//100:02d}.{cs%100:02d}"
            raw=HEAD+"".join(event(stamp(a),stamp(b),layer,style) for a,b,_,layer,style in rows)
            report=inspect_ass(raw)
            expected=[0,0,0]
            earlier=[]
            for a,b,n,layer,style in sorted(rows):
                active=[r for r in earlier if r[1]>a]
                expected[0]+=any(r[3:]==(layer,style) for r in active)
                expected[1]+=any(r[3]==layer and r[4]!=style for r in active)
                expected[2]+=any(r[3]!=layer for r in active)
                earlier.append((a,b,n,layer,style))
            actual=report["overlap_summary"]
            self.assertEqual(expected,[actual["same_lane_overlap_cues"],actual["same_layer_other_style_overlap_cues"],actual["other_layer_overlap_cues"]])

    def test_explicit_srt_with_ass_suffix_preserves_legacy_workflow(self):
        rc,r=self.report("1\n00:00:00,000 --> 00:00:01,000\nHi\n","--format","srt")
        self.assertEqual((rc,r["cues"]),(0,1));self.assertNotIn("format",r)

    def test_malformed_record_without_colon(self):
        rc,r=self.report(HEAD+"Dialogue 0,incorrect\n"+event())
        self.assertEqual(rc,1);self.assertEqual(r["valid_dialogues"],1)
        self.assertEqual(r["issues"][0]["code"],"record")


if __name__ == "__main__":
    unittest.main(verbosity=2)
