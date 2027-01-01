import unittest

from src.string_references import find_rip_relative_references


class StringReferenceTests(unittest.TestCase):
    def test_finds_x64_lea_rip_relative_reference(self):
        # 48 8D 0D disp32; instruction starts at 0x10, target is 0x30.
        data = bytearray(0x40)
        target = 0x30
        instruction = 0x10
        disp = target - (instruction + 7)
        data[instruction:instruction + 3] = b"\x48\x8d\x0d"
        data[instruction + 3:instruction + 7] = disp.to_bytes(4, "little", signed=True)
        result = find_rip_relative_references(bytes(data), [target], code_ranges=[(0, 0x20)])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["instruction_offset"], instruction)
        self.assertEqual(result[0]["target_offset"], target)
        self.assertEqual(result[0]["kind"], "lea_rip_relative")
        self.assertTrue(result[0]["no_hook_claim"])
        self.assertNotIn("address", result[0])

    def test_ignores_reference_outside_code_ranges(self):
        data = b"\x48\x8d\x0d\x19\x00\x00\x00" + b"\0" * 32
        result = find_rip_relative_references(data, [32], code_ranges=[(8, len(data))])
        self.assertEqual(result, [])

    def test_rejects_bad_target_offsets(self):
        with self.assertRaises(ValueError):
            find_rip_relative_references(b"\0" * 8, [-1], [(0, 8)])


if __name__ == "__main__":
    unittest.main()
