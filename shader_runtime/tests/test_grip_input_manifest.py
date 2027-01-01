import json
import unittest
from pathlib import Path

from src.grip_input_manifest import main


class GripInputManifestTests(unittest.TestCase):
    def test_manifest_stays_blocked_without_weapon_geometry(self):
        main()
        path = Path(__file__).parents[1] / "report" / "grip_input_manifest_mishty.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(report["summary"]["clips"], 32)
        self.assertEqual(report["summary"]["clips_with_meshes"], 0)
        self.assertFalse(report["contact_audit"]["can_measure_finger_tip_distance"])
        self.assertFalse(report["package_allowed"])


if __name__ == "__main__":
    unittest.main()
