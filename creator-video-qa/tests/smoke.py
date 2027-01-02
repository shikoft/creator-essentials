"""Offline smoke tests using generated colors/tone, no private media required."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "video_qa.py"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg/ffprobe required")
class VideoQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="creator-video-qa-")
        cls.root = Path(cls.temp.name)
        cls.video = cls.root / "fixture with spaces.mp4"
        cls.silent = cls.root / "silent.mp4"
        # 1.5s motion then 3.5s solid hold; 1.5s test tone then silence.
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error",
               "-f", "lavfi", "-i", "testsrc2=s=320x180:r=12:d=1.5",
               "-f", "lavfi", "-i", "color=c=navy:s=320x180:r=12:d=3.5",
               "-f", "lavfi", "-i", "sine=f=660:r=48000:d=1.5",
               "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=3.5",
               "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v];"
               "[2:a][3:a]concat=n=2:v=0:a=1[a]",
               "-map", "[v]", "-map", "[a]", "-c:v", "mpeg4", "-q:v", "3",
               "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.video)]
        subprocess.run(cmd, check=True, timeout=60)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(cls.video),
                        "-map", "0:v:0", "-an", "-c:v", "copy", str(cls.silent)], check=True, timeout=30)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def invoke(self, source, name, *options):
        out = self.root / name
        result = subprocess.run([sys.executable, str(SCRIPT), str(source), "--out",
                                 str(out), "--timeout", "40", *options],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=100)
        report = json.loads((out / "report.json").read_text(encoding="utf-8")) if out.exists() else None
        return result, out, report

    def test_valid_fixture_flags_hold_and_quiet_interval(self):
        result, out, report = self.invoke(self.video, "valid", "--samples", "6",
                                          "--expect-width", "320", "--expect-height", "180",
                                          "--expect-duration", "5", "--expect-fps", "12", "--require-audio")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["status"], "review_hints")
        self.assertEqual(report["checks"]["decode"]["status"], "pass")
        self.assertGreater(report["checks"]["decode"]["video_frames_reported"], 0)
        self.assertTrue(all(x["result"] == "pass" for x in report["requirements"]))
        self.assertEqual(report["media"]["audio"]["stream_count"], 1)
        freezes = report["checks"]["freezes"]["segments"]
        quiet = report["checks"]["silence"]["segments"]
        self.assertTrue(any(x["duration_seconds"] is not None and x["duration_seconds"] >= 3 for x in freezes))
        self.assertTrue(any(x["duration_seconds"] is not None and x["duration_seconds"] >= 3 for x in quiet))
        self.assertEqual(len(report["checks"]["samples"]["frames"]), 6)
        self.assertTrue((out / "contact-sheet.jpg").stat().st_size > 0)
        self.assertTrue(all((out / f["file"]).stat().st_size > 0 for f in report["checks"]["samples"]["frames"]))

    def test_disguised_concat_refused_in_both_modes(self):
        disguised = self.root / "not-a-playlist.mp4"
        disguised.write_text("ffconcat version 1.0\nfile 'silent.mp4'\n", encoding="utf-8")
        for mode, opts in (("metadata", ["--metadata-only"]), ("full", [])):
            result, _, report = self.invoke(disguised, "disguised-" + mode, *opts)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertEqual(report["status"], "probe_failed")
            self.assertIsNone(report["media"])

    def test_remuxed_matroska(self):
        source = self.root / "remux.mkv"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.silent),
                        "-c", "copy", str(source)], check=True, timeout=30)
        result, _, report = self.invoke(source, "mkv", "--samples", "1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["checks"]["decode"]["status"], "pass")

    def test_unknown_duration_does_not_claim_requested_samples_complete(self):
        source = self.root / "live-no-duration.mkv"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.silent),
                        "-c", "copy", "-live", "1", str(source)], check=True, timeout=30)
        result, _, report = self.invoke(source, "no-duration", "--samples", "6")
        self.assertIsNone(report["media"]["duration_seconds"])
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(report["checks"]["samples"]["requested_count"], 6)
        self.assertEqual(report["checks"]["samples"]["attempted_count"], 1)
        self.assertEqual(report["checks"]["samples"]["status"], "partial")
        self.assertIn("Duration unavailable", report["checks"]["samples"]["error"])

    def test_percent_pattern_in_output_directory_is_literal(self):
        result, out, report = self.invoke(self.silent, "valid%02d-folder", "--samples", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["checks"]["samples"]["status"], "complete")
        self.assertEqual(len(report["checks"]["samples"]["frames"]), 2)
        self.assertGreater((out / "contact-sheet.jpg").stat().st_size, 0)

    def test_unicode_output_with_ascii_console(self):
        out = self.root / "qa-tiếng-Việt"
        env = dict(os.environ, PYTHONIOENCODING="ascii")
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.video), "--out",
                                str(out), "--metadata-only"], env=env,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertIn(b"Report directory:", result.stdout)
        self.assertEqual(json.loads((out/"report.json").read_text(encoding="utf-8"))["status"], "metadata_only")

    def test_version(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--version"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "1.0.3")

    def test_missing_input(self):
        result, out, report = self.invoke(self.root / "does-not-exist.mp4", "missing")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(out.exists())
        self.assertIsNone(report)

    def test_malformed(self):
        source = self.root / "malformed.mp4"
        source.write_bytes(b"not an actual video\x00\x01")
        result, _, report = self.invoke(source, "malformed")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["status"], "probe_failed")
        self.assertIsNone(report["media"])

    def test_missing_audio_requirement(self):
        result, _, report = self.invoke(self.silent, "no-audio", "--require-audio", "--samples", "0")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "requirements_failed")
        self.assertFalse(report["media"]["audio"]["present"])
        self.assertEqual(report["checks"]["silence"]["status"], "not_applicable_no_audio")

    def test_metadata_only(self):
        result, out, report = self.invoke(self.video, "metadata", "--metadata-only", "--expect-fps", "12")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["status"], "metadata_only")
        self.assertEqual(report["checks"]["decode"]["status"], "skipped_metadata_only")
        self.assertFalse((out / "samples").exists())

    def test_mismatch_requirement(self):
        result, _, report = self.invoke(self.video, "wrong-fps", "--metadata-only", "--expect-fps", "24")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["requirements"][0]["result"], "fail")

    def test_existing_directory_is_not_overwritten(self):
        out = self.root / "already-exists"
        out.mkdir()
        marker = out / "marker.txt"
        marker.write_text("keep", encoding="utf-8")
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.video), "--out", str(out)],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(marker.read_text(), "keep")
        self.assertFalse((out / "report.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
