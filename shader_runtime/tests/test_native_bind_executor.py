import unittest
from pathlib import Path

from src.native_bind_executor import build_execution_contract, load_json


class NativeBindExecutorTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parents[1]
        self.root = root
        self.adaptation = load_json(root / "config" / "model_adaptation_mishty.json")
        self.retarget = load_json(root / "report" / "model_first_retarget_mishty.json")

    def test_contract_keeps_native_geometry_and_writes_new_output(self):
        contract = build_execution_contract(self.adaptation, self.retarget)
        self.assertEqual(contract["mode"], "native_bind_animation_only")
        self.assertTrue(contract["geometry"]["preserve_native_mesh_vertices"])
        self.assertFalse(contract["geometry"]["fit_geometry_to_stock_skeleton"])
        self.assertNotEqual(contract["outputs"]["blend"], str(self.root / ".." / "work" / "output" / "Mishty_styled.blend"))

    def test_finger_roots_and_weapon_scale_are_locked(self):
        contract = build_execution_contract(self.adaptation, self.retarget)
        self.assertIn("finger10", contract["animation"]["required_finger_roots"])
        self.assertIn("finger40", contract["animation"]["required_finger_roots"])
        self.assertFalse(contract["weapon_attachment"]["handholder_scale"])
        self.assertFalse(contract["weapon_attachment"]["weapon_scale"])

    def test_stable_version_is_never_overwritten(self):
        contract = build_execution_contract(self.adaptation, self.retarget)
        self.assertTrue(contract["safety"]["preserve_stable_version"])
        self.assertTrue(contract["safety"]["require_pose_report_before_package"])


if __name__ == "__main__":
    unittest.main()
