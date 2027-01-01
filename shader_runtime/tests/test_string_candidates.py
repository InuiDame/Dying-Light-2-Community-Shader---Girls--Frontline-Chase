import tempfile
import unittest
from pathlib import Path

from src.string_candidates import classify_string, scan_bytes, scan_module_strings


class StringCandidateTests(unittest.TestCase):
    def test_classifies_render_material_and_shader_hints(self):
        self.assertEqual(classify_string("CreateTextureResource")["category"], "resource")
        self.assertEqual(classify_string("MaterialShaderPipeline")["category"], "material")
        self.assertTrue(classify_string("MaterialShaderPipeline")["no_hook_claim"])

    def test_scans_ascii_and_utf16le_strings(self):
        payload = b"xxCreateTexture\0" + "PlayerMaterial".encode("utf-16le") + b"\0\0"
        result = scan_bytes(payload, min_length=5)
        names = {item["text"] for item in result["candidates"]}
        self.assertTrue(any("CreateTexture" in name for name in names))
        self.assertTrue(any("PlayerMaterial" in name for name in names))
        self.assertFalse(result["hook_signatures"])

    def test_report_reads_module_bytes_without_loading(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "module.dll"
            path.write_bytes(b"xxRenderDevice\0")
            report = scan_module_strings(path, min_length=5)
            self.assertEqual(report["mode"], "offline_string_scan_only")
            self.assertEqual(report["module"], str(path))
            self.assertGreaterEqual(report["candidate_count"], 1)
            self.assertTrue(report["safety"]["no_module_load"])


if __name__ == "__main__":
    unittest.main()
