import unittest

from src.call_target_clusters import cluster_targets


class CallTargetClusterTests(unittest.TestCase):
    def test_clusters_same_target_function_and_preserves_direction(self):
        targets = [
            {"instruction_offset": 100, "target_offset": 500, "kind": "call_rel32", "target_function": {"begin_rva": 1000, "end_rva": 1100}, "target_in_code": True},
            {"instruction_offset": 120, "target_offset": 500, "kind": "call_rel32", "target_function": {"begin_rva": 1000, "end_rva": 1100}, "target_in_code": True},
            {"instruction_offset": 200, "target_offset": 900, "kind": "jmp_rel8", "target_function": None, "target_in_code": True},
        ]
        result = cluster_targets(targets)
        self.assertEqual(result["cluster_count"], 2)
        self.assertEqual(result["clusters"][0]["reference_count"], 2)
        self.assertEqual(result["clusters"][0]["direction_counts"], {"call_rel32": 2})
        self.assertEqual(result["clusters"][0]["evidence_level"], "same_static_target_function")
        self.assertTrue(result["no_hook_claim"])

    def test_empty_targets_are_safe(self):
        self.assertEqual(cluster_targets([])["clusters"], [])


if __name__ == "__main__":
    unittest.main()
