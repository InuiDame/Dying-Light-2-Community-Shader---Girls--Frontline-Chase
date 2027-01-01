import unittest
from pathlib import Path

from src.animation_channel_report import build_channel_report, read_glb_channels


class AnimationChannelReportTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parents[1]
        self.root = root
        self.plan = __import__("json").loads((root / "report" / "model_first_retarget_mishty.json").read_text(encoding="utf-8"))
        self.glb = root.parent / "work" / "animation_exports" / "player_fpp" / "m_fpp_1hs_balancing_run_f.glb"

    def test_reads_real_glb_animation_channels(self):
        channels = read_glb_channels(self.glb)
        self.assertGreater(len(channels), 0)
        self.assertIn("pelvis", {c["node"] for c in channels})

    def test_report_forbids_geometry_warp_and_records_coverage(self):
        report = build_channel_report(self.plan, {"sample": self.glb})
        self.assertFalse(report["geometry_guard"]["apply_animation_to_geometry"])
        self.assertIn("sample", report["clips"])
        self.assertGreater(report["clips"]["sample"]["channel_count"], 0)
        self.assertIn("finger10", report["required_channels"]["finger_roots"])


if __name__ == "__main__":
    unittest.main()
