import unittest

from src.reference_windows import inspect_reference_window


class ReferenceWindowTests(unittest.TestCase):
    def test_extracts_window_and_detects_relative_call(self):
        data = bytearray(b"\x90" * 64)
        offset = 20
        data[offset - 5:offset] = b"\xE8\x01\x00\x00\x00"
        data[offset:offset + 7] = b"\x48\x8d\x0d\x01\x00\x00\x00"
        result = inspect_reference_window(bytes(data), offset, window=8)
        self.assertEqual(result["window_start"], 12)
        self.assertEqual(result["window_end"], 35)
        self.assertIn("call_rel32", result["control_flow_hints"])
        self.assertTrue(result["no_hook_claim"])
        self.assertNotIn("hook_target", result)

    def test_clamps_window_at_file_boundaries(self):
        result = inspect_reference_window(b"\x90" * 10, 0, window=8)
        self.assertEqual(result["window_start"], 0)
        self.assertEqual(result["window_end"], 10)

    def test_rejects_bad_offset_or_window(self):
        with self.assertRaises(ValueError):
            inspect_reference_window(b"\0" * 10, 10, window=2)
        with self.assertRaises(ValueError):
            inspect_reference_window(b"\0" * 10, 1, window=-1)


if __name__ == "__main__":
    unittest.main()
