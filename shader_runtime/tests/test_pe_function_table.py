import unittest

from src.pe_function_table import map_offset_to_function, parse_runtime_functions


class PeFunctionTableTests(unittest.TestCase):
    def test_parses_runtime_function_entries(self):
        data = (0x1000).to_bytes(4, "little") + (0x1100).to_bytes(4, "little") + (0x2000).to_bytes(4, "little")
        result = parse_runtime_functions(data, 0, 12)
        self.assertEqual(result[0]["begin_rva"], 0x1000)
        self.assertEqual(result[0]["end_rva"], 0x1100)
        self.assertEqual(result[0]["unwind_rva"], 0x2000)

    def test_maps_rva_to_function_range(self):
        functions = [{"begin_rva": 0x1000, "end_rva": 0x1100, "unwind_rva": 0x3000}]
        self.assertEqual(map_offset_to_function(0x20, functions, [(0x1000, 0x100)]), None)
        self.assertEqual(map_offset_to_function(0x1010, functions, [(0x1000, 0x100)]), functions[0])

    def test_rejects_misaligned_directory(self):
        with self.assertRaises(ValueError):
            parse_runtime_functions(b"\0" * 10, 0, 10)


if __name__ == "__main__":
    unittest.main()
