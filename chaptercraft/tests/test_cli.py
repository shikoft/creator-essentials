import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "chaptercraft.py"
class ChapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "markers.csv"
    def put(self, rows, header=("start", "title"), bom=False):
        f = io.StringIO(newline="")
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
        self.path.write_bytes(f.getvalue().encode("utf-8-sig" if bom else "utf-8"))
    def cli(self, *args, duration="30", code=0, fmt="json"):
        p = subprocess.run([sys.executable, str(SCRIPT), str(self.path), "--duration", duration, "--format", fmt, *args], capture_output=True)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        if fmt == "json":
            result = json.loads(p.stdout)
            self.assertEqual(result["ok"], code == 0)
            if code:
                self.assertIsNone(result["chapters_text"])
            return result
        return p
    def simple(self):
        self.put([("0", "Intro"), ("10", "Middle"), ("20", "End")])
    def test_01_exact_boundary(self):
        self.simple()
        r = self.cli()
        self.assertEqual(r["chapters_text"], "00:00 Intro\n00:10 Middle\n00:20 End\n")
        self.assertEqual([c["duration_ms"] for c in r["chapters"]], [10_000]*3)
    def test_02_unicode_and_quoted_commas_output_bytes(self):
        self.put([("0", "Việt Nam"), ("10", "Café, bánh"), ("20", "✨ Kết thúc")], bom=True)
        p = self.cli(fmt="text")
        self.assertIn("00:10 Café, bánh\n".encode("utf-8"), p.stdout)
        self.assertIn("✨".encode("utf-8"), p.stdout)
    def test_03_hour_and_mixed_formats(self):
        self.put([("0", "A"), ("60:01", "B"), ("1:01:05", "C")])
        r = self.cli(duration="1:01:20")
        self.assertEqual([x["start"] for x in r["chapters"]], ["00:00", "1:00:01", "1:01:05"])
    def test_04_header_reversed(self):
        self.put([("A", "0:00"), ("B", "0:10"), ("C", "0:20")], header=("title","start"))
        self.assertEqual(self.cli()["chapters"][1]["title"], "B")
    def test_05_first_must_be_zero(self):
        self.put([("1","A"),("11","B"),("21","C")])
        r=self.cli(duration="31",code=1)
        self.assertTrue(any("00:00" in e for e in r["errors"]))
    def test_06_at_least_three(self):
        self.put([("0","A"),("10","B")])
        self.assertTrue(any("three" in e for e in self.cli(code=1)["errors"]))
    def test_07_out_of_order_rejected_not_sorted(self):
        self.put([("0","A"),("20","C"),("10","B")])
        r=self.cli(code=1)
        self.assertTrue(any("ascending" in e for e in r["errors"]))
        self.assertEqual([c["title"] for c in r["chapters"]], ["A", "C", "B"])
    def test_08_duplicate_timestamp_rejected(self):
        self.put([("0","A"),("10","B"),("10","C")])
        self.assertTrue(any("ascending" in e for e in self.cli(code=1)["errors"]))
    def test_09_short_segment(self):
        self.put([("0","A"),("9","B"),("20","C")])
        self.assertTrue(any("shorter than 10" in e for e in self.cli(code=1)["errors"]))
    def test_10_last_segment_short_fractional_duration(self):
        self.simple()
        self.assertTrue(any("last formatted" in e for e in self.cli(duration="29.999",code=1)["errors"]))
    def test_11_marker_at_or_after_end(self):
        self.simple()
        for duration in ("20", "19.999"):
            with self.subTest(duration=duration):
                self.assertTrue(any("at or past" in e for e in self.cli(duration=duration,code=1)["errors"]))
    def test_12_fractional_default_reject(self):
        self.put([("0","A"),("10.001","B"),("20","C")])
        self.assertTrue(any("fractional marker" in e for e in self.cli(code=1)["errors"]))
    def test_13_floor_explicit_and_reports_discarded_ms(self):
        self.put([("0","A"),("10.999","B"),("20.003","C")])
        out=self.cli("--fractional","floor")
        self.assertEqual([x["rounded_down_ms"] for x in out["chapters"]],[0,999,3])
        self.assertEqual(len(out["warnings"]),4)  # two roundings + raw middle + tail <10s
    def test_14_floor_cannot_hide_nonzero_first(self):
        self.put([("0.1","A"),("10","B"),("20","C")])
        self.cli("--fractional","floor",code=1)
    def test_15_floor_cannot_hide_short_formatted_gap(self):
        self.put([("0","A"),("9.999","B"),("20","C")])
        self.cli("--fractional","floor",code=1)
    def test_16_duplicate_title_warning_unicode_nfc(self):
        self.put([("0","Café"),("10","CAFE\u0301"),("20","C")])
        self.assertTrue(any("repeats" in w for w in self.cli()["warnings"]))
    def test_17_invalid_time_tokens(self):
        for bad in ("1:60","00:1","1:99:00","00:00:01:12","-1","inf","1e2","1.0001","NaN","１２","1:02:60"):
            with self.subTest(value=bad):
                self.put([("0","A"),(bad,"B"),("20","C")])
                r=self.cli(code=1)
                self.assertTrue(any("timestamp" in e or "clock" in e or "frame" in e for e in r["errors"]))
    def test_18_empty_title_and_whitespace(self):
        self.put([("0","A"),("10","  "),("20","C")])
        self.assertTrue(any("empty title" in e for e in self.cli(code=1)["errors"]))
    def test_19_multiline_controls_and_unicode_separator(self):
        for title in ("Hi\nThere", "Hi\tThere", "Hi\u2028There", "Hi\x00There"):
            with self.subTest(title=title):
                self.put([("0","A"),("10",title),("20","C")])
                self.assertTrue(any("control" in e for e in self.cli(code=1)["errors"]))
    def test_formatting_only_title_rejected_but_joined_unicode_preserved(self):
        for invisible in ("\u200b", "\u2060", "\ufeff", "\u200d", "\uFE0F"):
            with self.subTest(invisible=repr(invisible)):
                self.put([("0", invisible), ("10","B"), ("20","C")])
                self.assertTrue(any("empty title" in e for e in self.cli(code=1)["errors"]))
        title = "👩\u200d💻 Tiếng Việt"
        self.put([("0", title), ("10","B"), ("20","C")])
        self.assertEqual(self.cli()["chapters"][0]["title"],title)
    def test_20_malformed_header(self):
        for header in (("start","title","extra"),("start","start"),("bad","title")):
            self.put([("0","A"),("10","B"),("20","C")],header=header)
            self.assertTrue(any("header" in e for e in self.cli(code=1)["errors"]))
    def test_21_wrong_field_count(self):
        self.put([("0","A"),("10","B","extra"),("20","C")])
        self.assertTrue(any("two fields" in e for e in self.cli(code=1)["errors"]))
    def test_22_invalid_quoted_csv(self):
        self.path.write_text('start,title\n0,"unclosed\n')
        self.cli(code=1)
    def test_unquoted_quote_rejected_but_escaped_title_preserved(self):
        self.path.write_text('start,title\n0,Intro\n10,Some"Title\n20,Ending\n',encoding="utf-8")
        self.assertTrue(any("quote in unquoted field" in e for e in self.cli(code=1)["errors"]))
        self.put([("0","Intro"),("10",'Some "Title", with comma'),("20","Ending")])
        self.assertEqual(self.cli()["chapters"][1]["title"],'Some "Title", with comma')
    def test_23_bad_utf8_and_missing(self):
        self.path.write_bytes(b"start,title\n0,\xff")
        self.cli(code=1)
        self.path.unlink()
        self.cli(code=1)
    def test_24_invalid_duration_and_zero(self):
        self.simple()
        for duration in ("0","-10","p","100:00:00"):
            self.cli(duration=duration,code=1)
    def test_25_no_text_output_on_failure(self):
        self.put([("2","A"),("12","B"),("22","C")])
        out=self.cli(code=1,fmt="text")
        self.assertEqual(out.stdout,b"")
        self.assertIn(b"Error:",out.stderr)
    def test_26_preserve_title_whitespace_policy(self):
        self.put([("0","  A  "),("10","B  C"),("20","D")])
        self.assertEqual(self.cli()["chapters_text"],"00:00 A\n00:10 B  C\n00:20 D\n")
    def test_27_last_fractional_duration_exact_valid(self):
        self.simple()
        self.assertEqual(self.cli(duration="30.125")["chapters"][-1]["duration_ms"],10125)
    def test_28_input_data_not_changed(self):
        self.simple()
        before=self.path.read_bytes()
        self.cli()
        self.assertEqual(before,self.path.read_bytes())
if __name__ == "__main__":
    unittest.main()
