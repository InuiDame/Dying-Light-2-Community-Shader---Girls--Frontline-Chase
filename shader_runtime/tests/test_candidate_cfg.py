import unittest

from src.candidate_cfg import analyze_function_cfg


class CandidateCfgTests(unittest.TestCase):
    def test_builds_basic_blocks_and_internal_branch(self):
        data = bytearray(b"\x90" * 32)
        data[4:6] = b"\xEB\x04"  # 4+2+4 = 10
        result = analyze_function_cfg(bytes(data), 0, len(data))
        self.assertEqual(result["status"], "static_cfg_only")
        self.assertIn(10, result["leaders"])
        self.assertTrue(any(item["kind"] == "jmp_rel8" for item in result["branches"]))
        self.assertTrue(result["no_hook_claim"])

    def test_rejects_invalid_range(self):
        result = analyze_function_cfg(b"abc", 2, 1)
        self.assertEqual(result["status"], "invalid_range")
        self.assertEqual(result["blocks"], [])


if __name__ == "__main__":
    unittest.main()
