import tempfile
import unittest
from pathlib import Path

from src.runtime_backend_evidence import analyze_evidence, scan_text


class RuntimeBackendEvidenceTests(unittest.TestCase):
    def test_scan_text_extracts_backend_tokens_without_claiming_runtime(self):
        result = scan_text("loaded runtime_dx12.dll and rd3d12_x64_rwdi.dll")
        self.assertEqual(result["backend_candidates"], ["DX12"])
        self.assertEqual(result["status"], "candidate_only")
        self.assertFalse(result["runtime_confirmed"])

    def test_explicit_log_line_can_be_marked_confirmed_with_source(self):
        result = scan_text("Renderer backend selected: DX11", source="game.log")
        self.assertEqual(result["backend_candidates"], ["DX11"])
        self.assertEqual(result["status"], "explicit_log_evidence")
        self.assertTrue(result["runtime_confirmed"])
        self.assertEqual(result["source"], "game.log")

    def test_first_present_directx_line_is_explicit_runtime_evidence(self):
        result = scan_text("[04:32] first present drawn with DirectX 11", source="GiveMeEverything.log")
        self.assertEqual(result["backend_candidates"], ["DX11"])
        self.assertEqual(result["status"], "explicit_log_evidence")
        self.assertTrue(result["runtime_confirmed"])
        self.assertIn("DirectX 11", result["evidence_phrases"])

    def test_scans_text_files_read_only_and_keeps_ambiguous_evidence_unconfirmed(self):
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "one.log"
            second = Path(td) / "two.ini"
            first.write_text("runtime_dx11.dll", encoding="utf-8")
            second.write_text("runtime_dx12.dll", encoding="utf-8")
            report = analyze_evidence([first, second])
            self.assertEqual(report["status"], "ambiguous")
            self.assertFalse(report["runtime_confirmed"])
            self.assertEqual(report["candidate_backends"], ["DX11", "DX12"])
            self.assertEqual(len(report["files"]), 2)
            self.assertEqual(first.read_text(encoding="utf-8"), "runtime_dx11.dll")

    def test_missing_file_is_reported_without_aborting(self):
        report = analyze_evidence([Path("missing-runtime-log.txt")])
        self.assertEqual(report["status"], "no_evidence")
        self.assertEqual(report["files"][0]["status"], "missing")


if __name__ == "__main__":
    unittest.main()
