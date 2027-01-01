import unittest

from src.evidence_scoring import score_node


class EvidenceScoringTests(unittest.TestCase):
    def test_resource_creation_candidate_scores_above_plain_resource(self):
        strong = score_node({"keyword_categories": ["resource"], "evidence_tags": ["correlated_static_function", "resource_creation_candidate"], "target_count": 1})
        plain = score_node({"keyword_categories": ["resource"], "evidence_tags": ["correlated_static_function"], "target_count": 1})
        self.assertGreater(strong["score"], plain["score"])
        self.assertEqual(strong["grade"], "high_static_candidate")
        self.assertTrue(strong["no_hook_claim"])

    def test_unmapped_target_is_capped(self):
        result = score_node({"keyword_categories": ["resource", "material"], "evidence_tags": ["unmapped_static_target"], "target_count": 3})
        self.assertLessEqual(result["score"], 30)
        self.assertEqual(result["grade"], "unmapped_low_confidence")

    def test_empty_node_is_low(self):
        result = score_node({})
        self.assertEqual(result["grade"], "weak_static_hint")


if __name__ == "__main__":
    unittest.main()
