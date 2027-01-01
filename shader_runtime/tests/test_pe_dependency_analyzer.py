import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.pe_dependency_analyzer import analyze_dependencies


class PeDependencyAnalyzerTests(unittest.TestCase):
    def _reports(self):
        return {
            "a.exe": {
                "imports": ["local.dll", "missing.dll"],
                "exports": ["CreateRenderer", "UnknownEntry"],
                "pe": {"architecture": "x64"},
            },
            "local.dll": {
                "imports": [],
                "pe": {"architecture": "x64"},
            },
        }

    def test_reports_imports_edges_missing_candidates_and_architecture(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exe = root / "a.exe"
            dll = root / "local.dll"
            exe.write_bytes(b"exe bytes")
            dll.write_bytes(b"dll bytes")
            reports = self._reports()
            with patch("src.pe_dependency_analyzer.inspect_pe", side_effect=lambda path: reports[Path(path).name]):
                result = analyze_dependencies([exe, dll])

        self.assertEqual(result["modules"][0]["imports"], ["local.dll", "missing.dll"])
        self.assertEqual(result["dependency_edges"][0]["target"], "local.dll")
        self.assertFalse(result["dependency_edges"][0]["ambiguous"])
        self.assertEqual(result["missing_dependencies"], ["missing.dll"])
        self.assertEqual(result["missing_dependency_candidates"][0]["reason"], "not present in supplied module set")
        self.assertEqual(result["architecture_consistency"]["status"], "consistent")
        candidates = result["modules"][0]["export_candidates"]
        self.assertEqual([item["category"] for item in candidates], ["renderer", "unknown"])
        self.assertTrue(all(item["no_hook_claim"] for item in candidates))

    def test_matching_is_case_insensitive_and_duplicate_local_names_are_ambiguous(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = [root / "a.exe", root / "Local.dll", root / "local.DLL"]
            for path in paths:
                path.write_bytes(b"bytes")
            reports = {
                path.name: {"imports": ["LOCAL.dll"] if path.name == "a.exe" else [], "pe": {"architecture": "x86"}}
                for path in paths
            }
            with patch("src.pe_dependency_analyzer.inspect_pe", side_effect=lambda path: reports[Path(path).name]):
                result = analyze_dependencies(paths)

        edge = result["dependency_edges"][0]
        self.assertTrue(edge["ambiguous"])
        self.assertEqual(len(edge["targets"]), 2)
        self.assertEqual(result["missing_dependencies"], [])

    def test_architecture_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exe, dll = root / "a.exe", root / "local.dll"
            exe.write_bytes(b"x")
            dll.write_bytes(b"x")
            reports = {
                "a.exe": {"imports": ["local.dll"], "pe": {"architecture": "x64"}},
                "local.dll": {"imports": [], "pe": {"architecture": "x86"}},
            }
            with patch("src.pe_dependency_analyzer.inspect_pe", side_effect=lambda path: reports[Path(path).name]):
                result = analyze_dependencies([exe, dll])

        self.assertEqual(result["dependency_edges"][0]["architecture"], "mismatch")
        self.assertEqual(result["architecture_consistency"]["status"], "inconsistent")
        self.assertTrue(result["architecture_consistency"]["mismatches"])

    def test_requires_at_least_one_path(self):
        with self.assertRaises(ValueError):
            analyze_dependencies([])


if __name__ == "__main__":
    unittest.main()
