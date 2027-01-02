import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "delivery_manifest.py"
SCHEMA = "shiko.delivery-manifest/v1"
SHA0 = hashlib.sha256(b"").hexdigest()
class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / "source"
        self.source.mkdir()
        self.copy = self.base / "copy"
        self.manifest = self.base / "manifest.json"

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, (result.stdout, result.stderr))
        data = json.loads(result.stdout)
        self.assertEqual(data["ok"], code == 0)
        return data

    def create(self, **kw):
        return self.cli("create", self.source, "--out", self.manifest, **kw)

    def clone(self):
        shutil.copytree(self.source, self.copy)

    def verify(self, *args, code=0):
        return self.cli("verify", self.copy, self.manifest, *args, code=code)

    def write_manifest(self, files):
        self.manifest.write_text(json.dumps({"schema": SCHEMA, "algorithm": "sha256", "files": files}), encoding="utf-8")

    def record(self, path="file.txt", size=0, sha=SHA0):
        return {"path": path, "size": size, "sha256": sha}

    def test_01_known_hash_utf8_nested_empty_and_hidden(self):
        (self.source / "sub").mkdir()
        files = {"sub/ảnh.txt": b"abc", "zero": b"", ".hidden": b"hi"}
        for path, data in files.items():
            (self.source / path).write_bytes(data)
        summary = self.create()
        self.assertEqual(summary["files"], 3)
        self.assertEqual(summary["bytes"], 5)
        actual = {r["path"]: r for r in json.loads(self.manifest.read_text())["files"]}
        for name, value in files.items():
            self.assertEqual(actual[name], self.record(name, len(value), hashlib.sha256(value).hexdigest()))
        self.clone()
        self.assertEqual(self.verify()["matched"], 3)

    def test_02_reproducible_manifest_from_equivalent_copy(self):
        (self.source / "b.txt").write_bytes(b"2")
        (self.source / "a.txt").write_bytes(b"1")
        self.create()
        self.clone()
        another = self.base / "another.json"
        self.cli("create", self.copy, "--out", another)
        self.assertEqual(self.manifest.read_bytes(), another.read_bytes())

    def test_03_missing_extra_same_length_changed(self):
        for p in ("a", "b", "c"):
            (self.source / p).write_bytes(b"old")
        self.create()
        self.clone()
        (self.copy / "a").write_bytes(b"new")
        (self.copy / "b").unlink()
        (self.copy / "d").write_bytes(b"new")
        report = self.verify(code=1)
        self.assertEqual(report["missing"], ["b"])
        self.assertEqual(report["extra"], ["d"])
        self.assertEqual(report["matched"], 1)
        self.assertEqual(report["changed"][0]["path"], "a")
        self.assertEqual(report["changed"][0]["actual_size"], 3)
        self.assertNotEqual(report["changed"][0]["actual_sha256"], report["changed"][0]["expected_sha256"])

    def test_04_extra_only_and_allow_extra(self):
        (self.source / "a").write_bytes(b"a")
        self.create()
        self.clone()
        (self.copy / "extra").write_bytes(b"")
        self.verify(code=1)
        report = self.verify("--allow-extra")
        self.assertEqual(report["extra"], ["extra"])

    def test_05_allow_extra_does_not_hide_missing_or_changed(self):
        (self.source / "a").write_bytes(b"a")
        (self.source / "b").write_bytes(b"b")
        self.create()
        self.clone()
        (self.copy / "a").unlink()
        (self.copy / "b").write_bytes(b"c")
        (self.copy / "c").write_bytes(b"c")
        data = self.verify("--allow-extra", code=1)
        self.assertEqual(data["missing"], ["a"])
        self.assertEqual(data["changed"][0]["path"], "b")

    def test_06_duplicate_bytes_not_deleted(self):
        for p in ("a", "b"):
            (self.source / p).write_bytes(b"dup")
        data = self.create()
        self.assertEqual(data["duplicate_content"][0]["paths"], ["a", "b"])
        self.assertTrue((self.source / "a").is_file() and (self.source / "b").is_file())

    def test_07_refuse_overwrite_original_bytes_unchanged(self):
        self.manifest.write_bytes(b"do not touch")
        self.create(code=2)
        self.assertEqual(self.manifest.read_bytes(), b"do not touch")

    def test_08_refuse_inside_folder(self):
        result = self.cli("create", self.source, "--out", self.source / "manifest.json", code=2)
        self.assertIn("outside", result["error"])
        self.assertFalse((self.source / "manifest.json").exists())

    def test_09_reject_out_inside_folder_via_symlink_parent(self):
        try:
            (self.base / "alias").symlink_to(self.source, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unsupported")
        self.cli("create", self.source, "--out", self.base / "alias" / "m.json", code=2)
        self.assertFalse((self.source / "m.json").exists())

    def test_10_symlink_input_refused(self):
        target = self.base / "private"
        target.write_bytes(b"not part of handoff")
        link = self.source / "out"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unsupported")
        self.create(code=2)
        self.assertFalse(self.manifest.exists())

    def test_11_symlink_directory_refused(self):
        try:
            (self.source / "loop").symlink_to(self.source, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unsupported")
        self.create(code=2)
        self.assertFalse(self.manifest.exists())

    def test_12_dangling_output_link_is_not_overwritten(self):
        target = self.base / "does-not-exist"
        try:
            self.manifest.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unsupported")
        self.create(code=2)
        self.assertTrue(self.manifest.is_symlink())
        self.assertFalse(target.exists())

    def test_13_fifo_refused_without_reading(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFO unavailable")
        os.mkfifo(self.source / "pipe")
        self.create(code=2)

    def test_14_case_collision(self):
        (self.source / "Help").write_bytes(b"a")
        (self.source / "help").write_bytes(b"b")
        if len(list(self.source.iterdir())) != 2:
            self.skipTest("case-insensitive filesystem")
        data = self.create(code=2)
        self.assertIn("collision", data["error"])

    def test_15_nfc_collision(self):
        (self.source / "é").write_bytes(b"a")
        (self.source / "e\u0301").write_bytes(b"b")
        if len(list(self.source.iterdir())) != 2:
            self.skipTest("filesystem normalizes names")
        self.assertIn("collision", self.create(code=2)["error"])

    def test_16_unsafe_portable_name(self):
        if os.name == "nt":
            self.skipTest("NT refuses reserved filename itself")
        (self.source / "CON.txt").write_bytes(b"a")
        self.assertIn("portable", self.create(code=2)["error"])

    def test_17_malicious_relative_paths_rejected(self):
        self.copy.mkdir()
        for path in ("../secret", "x/../../outside", "/etc/passwd", "C:/secret", "a\\b", "a//b", "./x", "x/NUL"):
            with self.subTest(path=path):
                self.write_manifest([self.record(path)])
                self.verify(code=2)

    def test_18_manifest_duplicate_keys_rejected(self):
        self.copy.mkdir()
        self.manifest.write_text('{"schema":"a","schema":"b","algorithm":"sha256","files":[]}')
        self.verify(code=2)

    def test_19_manifest_unsupported_schema_and_broken_json(self):
        self.copy.mkdir()
        for payload in ("{bad-json", '{"schema":"other","algorithm":"sha256","files":[]}', "[]"):
            with self.subTest(payload=payload):
                self.manifest.write_text(payload)
                self.verify(code=2)

    def test_20_manifest_record_validation(self):
        self.copy.mkdir()
        for rec in (self.record(size=True), self.record(size=-1), self.record(size=1.0),
                    self.record(sha="x"), self.record(sha=SHA0.upper()),
                    {"path": "x", "size": 0, "sha256": SHA0, "extra": 1}, None):
            with self.subTest(rec=rec):
                self.write_manifest([rec])
                self.verify(code=2)

    def test_21_manifest_file_directory_collision(self):
        self.copy.mkdir()
        self.write_manifest([self.record("a"), self.record("a/b")])
        self.verify(code=2)

    def test_22_manifest_duplicates_and_parent_case_collision(self):
        self.copy.mkdir()
        for paths in (["a", "a"], ["A/x", "a/y"], ["é/a", "e\u0301/b"]):
            with self.subTest(paths=paths):
                self.write_manifest([self.record(p) for p in paths])
                self.verify(code=2)

    def test_23_empty_folder_and_empty_dirs_not_tracked(self):
        (self.source / "empty").mkdir()
        self.create()
        self.copy.mkdir()
        self.assertEqual(self.verify()["matched"], 0)

    def test_24_output_parent_missing(self):
        self.cli("create", self.source, "--out", self.base / "missing" / "m.json", code=2)
        self.assertFalse((self.base / "missing").exists())

    def test_25_large_chunk_boundary(self):
        content = b"x" * (1024 * 1024 + 17)
        (self.source / "large").write_bytes(content)
        self.create()
        self.assertEqual(json.loads(self.manifest.read_text())["files"][0]["sha256"], hashlib.sha256(content).hexdigest())

    def test_26_wrong_root_and_manifest_inside_verify(self):
        self.cli("create", self.base / "missing", "--out", self.manifest, code=2)
        self.copy.mkdir()
        inside = self.copy / "m"
        inside.write_text("{}")
        self.cli("verify", self.copy, inside, code=2)

    def test_27_many_small_files_copy_and_change(self):
        for i in range(1000):
            path = self.source / f"dir-{i//50:02d}" / f"asset-{i:05d}.txt"
            path.parent.mkdir(exist_ok=True)
            path.write_text(f"{i:05d}", encoding="ascii")
        self.assertEqual(self.create()["files"],1000)
        self.clone()
        self.assertEqual(self.verify()["matched"],1000)
        changed = self.copy / "dir-00" / "asset-00000.txt"
        changed.write_text("99999",encoding="ascii")
        report = self.verify(code=1)
        self.assertEqual(report["matched"],999)
        self.assertEqual(report["changed"][0]["path"],"dir-00/asset-00000.txt")

if __name__ == "__main__":
    unittest.main()
