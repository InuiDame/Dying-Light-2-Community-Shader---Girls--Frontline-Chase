import unittest
from pathlib import Path

from src.model_adaptation import load_adaptation, validate_adaptation, build_calibration_plan


class ModelAdaptationTests(unittest.TestCase):
    def test_native_model_contract_is_valid(self):
        path = Path(__file__).parents[1] / "config" / "model_adaptation_mishty.json"
        plan = load_adaptation(path)
        self.assertEqual(validate_adaptation(plan), [])
        self.assertTrue(plan["geometry_policy"]["preserve_native_proportions"])
        self.assertFalse(plan["geometry_policy"]["fit_geometry_to_stock_skeleton"])

    def test_calibration_plan_uses_animation_retarget_not_geometry_warp(self):
        path = Path(__file__).parents[1] / "config" / "model_adaptation_mishty.json"
        plan = load_adaptation(path)
        result = build_calibration_plan(plan)
        self.assertEqual(result["geometry_mode"], "native_model_bind")
        self.assertEqual(result["animation_mode"], "retarget_to_native_bind")
        self.assertNotIn("stock_skeleton_geometry", result["sources"])


if __name__ == "__main__":
    unittest.main()
