import tempfile
import unittest
from pathlib import Path

from src.string_context import scan_context_bytes, scan_module_context


class StringContextTests(unittest.TestCase):
    def test_context_keeps_window_and_section_without_hook_claim(self):
        data = b"prefix\0CreateMaterial\0suffix-texture\0" + b"\x90" * 32
        report = scan_context_bytes(
            data,
            candidates=[{"offset": 7, "text": "CreateMaterial", "encoding": "ascii", "category": "material"}],
            sections=[{"name": ".rdata", "raw_offset": 0, "raw_size": len(data)}],
            window=8,
        )
        self.assertEqual(report["contexts"][0]["section"], ".rdata")
        self.assertEqual(report["contexts"][0]["window_start"], 0)
        self.assertTrue(any("suffix" in item for item in report["contexts"][0]["nearby_ascii"]))
        self.assertTrue(report["contexts"][0]["no_hook_claim"])
        self.assertNotIn("address", report["contexts"][0])

    def test_module_context_is_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "module.dll"
            path.write_bytes(b"xxTextureResource\0")
            report = scan_module_context(path, min_length=5, window=12)
            self.assertEqual(report["mode"], "offline_string_context_only")
            self.assertTrue(report["safety"]["no_module_load"])
            self.assertGreaterEqual(report["context_count"], 1)


if __name__ == "__main__":
    unittest.main()
