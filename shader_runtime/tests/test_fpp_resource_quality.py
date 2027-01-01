import json
import unittest
from pathlib import Path

from src.fpp_resource_quality import main, load


class FppResourceQualityTests(unittest.TestCase):
    def test_existing_audit_has_no_stock_hits(self):
        source = load()
        self.assertTrue(source["pass"])
        self.assertEqual(source["stock_mesh_hits"], [])
        self.assertEqual(source["stock_material_hits"], [])

    def test_writer_keeps_package_blocked(self):
        main()
        path = Path(__file__).parents[1] / "report" / "fpp_resource_quality_mishty.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(report["pass"])
        self.assertFalse(report["package_allowed"])
        self.assertEqual(report["stock_hits"]["mesh"], 0)
        self.assertEqual(report["stock_hits"]["material"], 0)


if __name__ == "__main__":
    unittest.main()
