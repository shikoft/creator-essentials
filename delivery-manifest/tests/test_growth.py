"""Regression for concurrent growth without costly, flaky timing races."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "delivery_manifest.py"
spec = importlib.util.spec_from_file_location("delivery_manifest_under_test", SCRIPT)
manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manifest)


class GrowthTests(unittest.TestCase):
    def test_append_detected_without_hashing_appended_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.bin"
            original_size = 1024 * 1024 + 73
            path.write_bytes(b"A" * original_size)
            real_hash = hashlib.sha256()
            total_hashed = [0]

            def update(block):
                total_hashed[0] += len(block)
                real_hash.update(block)
                if total_hashed[0] == 1024 * 1024:
                    with path.open("ab") as out:
                        out.write(b"B" * (2 * 1024 * 1024))

            class ObservedHash:
                def update(self, block):
                    update(block)

                def hexdigest(self):
                    return real_hash.hexdigest()

            with patch.object(manifest.hashlib, "sha256", return_value=ObservedHash()):
                with self.assertRaisesRegex(manifest.Problem, "grew while hashing"):
                    manifest.digest_file(path)
            self.assertLessEqual(total_hashed[0], original_size)


if __name__ == "__main__":
    unittest.main()
