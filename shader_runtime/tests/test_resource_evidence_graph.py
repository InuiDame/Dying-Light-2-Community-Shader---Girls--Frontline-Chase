import unittest

from src.resource_evidence_graph import build_evidence_graph


class ResourceEvidenceGraphTests(unittest.TestCase):
    def test_links_function_targets_and_keywords(self):
        clusters = [{
            "target_key": "100:200",
            "target_function": {"begin_rva": 100, "end_rva": 200},
            "targets": [{"kind": "call_rel32", "text": "CreateShaderResourceView", "category": "resource"}],
            "evidence_level": "same_static_target_function",
        }]
        windows = [{"reference_offset": 50, "text": "MaterialTexture", "category": "material", "control_flow_hints": ["call_rel32"]}]
        graph = build_evidence_graph(clusters, windows)
        self.assertEqual(graph["node_count"], 1)
        self.assertEqual(graph["nodes"][0]["keyword_categories"], ["material", "resource"])
        self.assertIn("resource_creation_candidate", graph["nodes"][0]["evidence_tags"])
        self.assertTrue(graph["no_hook_claim"])

    def test_unmapped_cluster_is_not_upgraded(self):
        graph = build_evidence_graph([{"target_key": "unmapped", "target_function": None, "targets": [{"kind": "call_rel32", "text": "Texture", "category": "resource"}], "evidence_level": "unmapped_static_target"}], [])
        self.assertEqual(graph["nodes"][0]["evidence_tags"], ["unmapped_static_target"])


if __name__ == "__main__":
    unittest.main()
