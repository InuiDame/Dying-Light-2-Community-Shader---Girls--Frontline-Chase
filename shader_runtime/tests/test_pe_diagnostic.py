import hashlib
import tempfile
import unittest
from pathlib import Path

from src.pe_diagnostic import (
    PEFormatError,
    classify_export_symbol,
    filter_export_candidates,
    inspect_pe,
)


class PeDiagnosticTests(unittest.TestCase):
    def test_reads_local_stub_dll_without_loading_it(self):
        path = Path(__file__).parents[1] / "build_stub" / "Debug" / "dl2_player_shader_runtime_stub.dll"
        if not path.exists():
            self.skipTest("local stub DLL is not built")
        report = inspect_pe(path)
        self.assertEqual(report["dos"]["signature"], "MZ")
        self.assertEqual(report["pe"]["architecture"], "x64")
        self.assertEqual(report["pe"]["optional_header"], "PE32+")
        self.assertIn("KERNEL32.dll", report["imports"])
        self.assertIn("dl2_runtime_stub_version", report["exports"])
        self.assertEqual(report["size"], path.stat().st_size)
        self.assertEqual(report["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_rejects_non_pe_bytes_without_side_effects(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "not-a-pe.bin"
            path.write_bytes(b"not a PE")
            before = path.read_bytes()
            with self.assertRaises(PEFormatError):
                inspect_pe(path)
            self.assertEqual(path.read_bytes(), before)

    def test_export_filter_classifies_keywords_and_never_claims_hooks(self):
        self.assertEqual(classify_export_symbol("CreateRenderer"), ("renderer", ["renderer", "render"]))
        self.assertEqual(classify_export_symbol("GetTextureData"), ("resource", ["texture"]))
        self.assertEqual(classify_export_symbol("SetMaterialShader"), ("material", ["material", "mat"]))
        candidates = filter_export_candidates(["CreateRenderer", "CompileShader", "Unrelated"])
        self.assertEqual([item["category"] for item in candidates], ["renderer", "shader", "unknown"])
        self.assertTrue(all(item["no_hook_claim"] for item in candidates))

    def test_optional_version_is_null_when_resource_is_absent(self):
        path = Path(__file__).parents[1] / "build_stub" / "Debug" / "dl2_player_shader_runtime_stub.dll"
        if not path.exists():
            self.skipTest("local stub DLL is not built")
        self.assertIsNone(inspect_pe(path)["version"])


if __name__ == "__main__":
    unittest.main()
