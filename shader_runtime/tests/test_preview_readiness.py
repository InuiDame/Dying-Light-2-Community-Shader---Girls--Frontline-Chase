import json
import unittest
from pathlib import Path

from src.preview_readiness import find_blender, main


class PreviewReadinessTests(unittest.TestCase):
    def test_blender_lookup_is_non_destructive(self):
        value = find_blender()
        self.assertTrue(value is None or value.endswith("blender") or value.endswith("blender.exe"))

    def test_report_always_blocks_packaging(self):
        main()
        path = Path(__file__).parents[1] / "report" / "model_first_preview_readiness_mishty.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(report["package_allowed"])
        self.assertFalse(report["offline_fallback"]["fpp_tpp_skinned_render"])
        self.assertFalse(report["offline_fallback"]["weapon_geometry_contact"])


if __name__ == "__main__":
    unittest.main()
