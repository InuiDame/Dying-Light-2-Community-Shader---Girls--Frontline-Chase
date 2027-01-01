import unittest
from pathlib import Path

from src.model_first_retarget import build_retarget_plan, load_json
from src.model_adaptation import load_adaptation


class ModelFirstRetargetTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parents[1]
        self.adaptation = load_adaptation(root / "config" / "model_adaptation_mishty.json")
        self.calibration = load_json(root / "report" / "model_first_calibration_mishty.json")

    def test_plan_retargets_channels_without_geometry_warp(self):
        plan = build_retarget_plan(self.adaptation, self.calibration)
        self.assertEqual(plan["status"], "plan_ready_no_geometry_warp")
        self.assertTrue(plan["bind_pose"]["preserve_native_mesh_vertices"])
        self.assertFalse(plan["geometry_guard"]["fit_geometry_to_stock_skeleton"])
        self.assertFalse(plan["geometry_guard"]["allow_global_model_scale"])

    def test_finger_roots_and_twist_channels_are_present(self):
        plan = build_retarget_plan(self.adaptation, self.calibration)
        self.assertEqual(plan["finger_chains"]["index"]["dl2"][0], "finger10")
        self.assertEqual(plan["finger_chains"]["little"]["dl2"][-1], "finger42")
        self.assertEqual(plan["twist_channels"]["left_forearm_twist_1"], "l_foretwist1")

    def test_segment_calibration_is_measurement_only(self):
        plan = build_retarget_plan(self.adaptation, self.calibration)
        upperarm = plan["segment_calibration"]["l_upperarm"]
        self.assertFalse(upperarm["apply_to_geometry"])
        self.assertEqual(upperarm["use_for"], "local_joint_frame_and_animation_timing")


if __name__ == "__main__":
    unittest.main()
