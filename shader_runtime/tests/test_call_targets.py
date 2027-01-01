import unittest

from src.call_targets import find_relative_targets


class CallTargetTests(unittest.TestCase):
    def test_resolves_call_and_jmp_rel32(self):
        data = bytearray(b"\x90" * 64)
        data[10] = 0xE8
        data[11:15] = (20 - 15).to_bytes(4, "little", signed=True)
        data[30] = 0xE9
        data[31:35] = (50 - 35).to_bytes(4, "little", signed=True)
        result = find_relative_targets(bytes(data), [(0, 64)])
        self.assertEqual([(x["kind"], x["target_offset"]) for x in result], [("call_rel32", 20), ("jmp_rel32", 50)])
        self.assertTrue(all(x["no_hook_claim"] for x in result))

    def test_resolves_short_jump(self):
        data = bytearray(b"\x90" * 16)
        data[2] = 0xEB
        data[3] = 5
        result = find_relative_targets(bytes(data), [(0, 16)])
        self.assertEqual(result[0]["target_offset"], 9)
        self.assertEqual(result[0]["kind"], "jmp_rel8")

    def test_ignores_outside_code_ranges(self):
        data = b"\xE8\x00\x00\x00\x00" + b"\0" * 10
        self.assertEqual(find_relative_targets(data, [(5, 15)]), [])


if __name__ == "__main__":
    unittest.main()
