import unittest

from src.reference_clusters import cluster_references


class ReferenceClusterTests(unittest.TestCase):
    def test_clusters_nearby_references_and_counts_categories(self):
        refs = [
            {"instruction_offset": 100, "target_offset": 1000, "text": "CreateShaderResourceView", "category": "resource", "no_hook_claim": True},
            {"instruction_offset": 120, "target_offset": 1020, "text": "MaterialTexture", "category": "material", "no_hook_claim": True},
            {"instruction_offset": 900, "target_offset": 3000, "text": "Present", "category": "renderer", "no_hook_claim": True},
        ]
        result = cluster_references(refs, distance=64)
        self.assertEqual(result["cluster_count"], 2)
        first = result["clusters"][0]
        self.assertEqual(first["reference_count"], 2)
        self.assertEqual(first["category_counts"], {"material": 1, "resource": 1})
        self.assertEqual(first["evidence_level"], "correlated_static_text")
        self.assertTrue(first["no_hook_claim"])

    def test_empty_references_are_safe(self):
        result = cluster_references([], distance=16)
        self.assertEqual(result["cluster_count"], 0)
        self.assertEqual(result["clusters"], [])
        self.assertTrue(result["no_hook_claim"])

    def test_negative_distance_rejected(self):
        with self.assertRaises(ValueError):
            cluster_references([], distance=-1)


if __name__ == "__main__":
    unittest.main()
