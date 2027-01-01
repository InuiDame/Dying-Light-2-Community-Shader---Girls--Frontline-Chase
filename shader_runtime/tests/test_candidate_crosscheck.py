import unittest

from src.candidate_crosscheck import crosscheck_node


class CandidateCrosscheckTests(unittest.TestCase):
    def test_crosscheck_records_identity_section_imports_and_local_text(self):
        module = {
            "path": "rd3d11_x64_rwdi.dll",
            "sha256": "abc123",
            "size": 1000,
            "pe": {"architecture": "x64", "machine": {"name": "AMD64"}},
            "version": {"fixed": {"file_version": "1.2.3.4"}, "strings": {}},
            "imports": ["d3d11.dll", "dxgi.dll", "kernel32.dll"],
            "sections": [
                {"name": ".text", "virtual_address": 0x1000, "virtual_size": 0x400, "raw_offset": 0x200, "raw_size": 0x400},
            ],
        }
        node = {
            "node_id": 0,
            "target_key": "4352:4384",
            "target_function": {"begin_rva": 0x1100, "end_rva": 0x1180, "unwind_rva": 0x9000},
            "priority": {"score": 35, "grade": "medium_static_candidate"},
        }
        windows = [
            {"instruction_offset": 0x300, "target_offset": 0x700, "text": "CreateShaderResourceView", "category": "resource"},
            {"instruction_offset": 0x500, "target_offset": 0x701, "text": "outside", "category": "renderer"},
        ]
        result = crosscheck_node(module, node, windows)
        self.assertEqual(result["module_sha256"], "abc123")
        self.assertEqual(result["architecture"], "x64")
        self.assertEqual(result["section"]["name"], ".text")
        self.assertEqual(result["imports"]["d3d11_related"], ["d3d11.dll", "dxgi.dll"])
        self.assertEqual(result["resource_api_texts"], ["CreateShaderResourceView"])
        self.assertTrue(result["no_hook_claim"])

    def test_crosscheck_marks_missing_runtime_evidence(self):
        module = {"sha256": "deadbeef", "pe": {"architecture": "x64"}, "imports": [], "sections": []}
        node = {"node_id": 1, "target_function": {"begin_rva": 0x2000, "end_rva": 0x2100}, "priority": {"score": 35}}
        result = crosscheck_node(module, node, [])
        self.assertEqual(result["section"], None)
        self.assertEqual(result["resource_api_texts"], [])
        self.assertEqual(result["conclusion"], "static_evidence_insufficient_for_runtime_claim")


if __name__ == "__main__":
    unittest.main()
