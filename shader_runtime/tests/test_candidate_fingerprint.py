import unittest

from src.candidate_fingerprint import fingerprint_candidate


class CandidateFingerprintTests(unittest.TestCase):
    def test_fingerprints_function_bytes_and_local_relative_targets(self):
        data = bytearray(b"\x90" * 0x80)
        data[0x10:0x15] = b"\xE8\x05\x00\x00\x00"
        node = {
            "node_id": 7,
            "target_key": "4096:4160",
            "target_function": {"begin_rva": 0x1010, "end_rva": 0x1050},
        }
        section = {"name": ".text", "virtual_address": 0x1000, "raw_offset": 0, "raw_size": len(data), "virtual_size": len(data)}
        result = fingerprint_candidate(data, node, section, window=8)
        self.assertEqual(result["byte_count"], 0x50)
        self.assertEqual(result["sha256"], "af688c58439f691b0947ecc81eea2f691ce3a6e5d1d72ed10e070da1d4f2ec33")
        self.assertEqual(result["relative_targets"][0]["kind"], "call_rel32")
        self.assertTrue(result["no_hook_claim"])

    def test_invalid_or_unmapped_function_is_not_fingerprinted(self):
        result = fingerprint_candidate(b"abc", {"target_function": None}, None)
        self.assertIsNone(result["sha256"])
        self.assertEqual(result["status"], "unmapped_or_invalid")


if __name__ == "__main__":
    unittest.main()
