import json
import unittest
from pathlib import Path

from src.pose_quality_report import graph_audit, load, main


class PoseQualityReportTests(unittest.TestCase):
    def test_graph_audit_does_not_overclaim(self):
        audit = graph_audit()
        self.assertIn(audit["player_graph_parse_status"], {"incomplete_packed_value_relocation_support", "parsed"})
        self.assertFalse(audit["usable_for_runtime_layer_claim"])

    def test_existing_evidence_is_safe(self):
        replay = load("grip_replay_mishty.json")
        contract = load("model_first_execution_contract_mishty.json")
        self.assertEqual(replay["package_allowed"], False)
        self.assertEqual(contract["outputs"]["package_allowed"], False)
        self.assertLess(replay["summary"]["max_length_error_m"], 1e-7)

    def test_report_writer_keeps_package_blocked(self):
        main()
        path = Path(__file__).parents[1] / "report" / "model_first_pose_quality_mishty.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(report["package_allowed"])
        self.assertFalse(report["validation_gates"]["skinned_fpp_preview"])
        self.assertFalse(report["validation_gates"]["in_game_fpp_tpp_check"])


if __name__ == "__main__":
    unittest.main()
