import json
import tempfile
import unittest
from pathlib import Path

from src.player_material_scan import (
    _safe_report_path,
    classify_player_resource,
    load_config,
    scan_pak,
    validate_assembly_json,
)


class PlayerMaterialScanTests(unittest.TestCase):
    def test_classifies_player_material_and_slots(self):
        self.assertEqual(classify_player_resource("player_default_torso_tpp.mat"), "player_material")
        self.assertEqual(classify_player_resource("models/player/player_tpp_skeleton.model"), "player_assembly")
        self.assertEqual(classify_player_resource("npc_aiden_hair.msh"), "excluded_shared_or_npc")

    def test_scan_pak_reports_player_assembly_without_loading_game(self):
        with tempfile.TemporaryDirectory() as td:
            pak = Path(td) / "data2.pak"
            import zipfile
            with zipfile.ZipFile(pak, "w") as z:
                z.writestr("models/player/player_tpp_skeleton.model", b"{}")
                z.writestr("models/player/player_fpp_skeleton.model", b"{}")
                z.writestr("readme.txt", b"x")
            result = scan_pak(pak)
            self.assertEqual(result["player_assemblies"], [
                "models/player/player_fpp_skeleton.model",
                "models/player/player_tpp_skeleton.model",
            ])
            self.assertEqual(result["unknown_count"], 1)

    def test_scan_pak_reports_player_assembly_slot_census_and_materials(self):
        with tempfile.TemporaryDirectory() as td:
            pak = Path(td) / "data2.pak"
            import zipfile
            model = {
                "version": 6,
                "slots": [
                    {
                        "slotUid": 12,
                        "name": "TORSO",
                        "filterText": "torso",
                        "tagsBits": 0,
                        "shadowMaps": 15,
                        "meshResources": {"resources": [{
                            "name": "player_torso.msh",
                            "selected": True,
                            "materialsData": [{"number": 1, "name": "player_default_torso_tpp.mat"}],
                        }]},
                    },
                    {
                        "slotUid": 13,
                        "name": "HEAD",
                        "filterText": "head",
                        "tagsBits": 0,
                        "shadowMaps": 15,
                        "meshResources": {"resources": []},
                    },
                ],
            }
            with zipfile.ZipFile(pak, "w") as z:
                z.writestr("models/player/player_tpp_skeleton.model", json.dumps(model))
                z.writestr("player_default_torso_tpp.mat", b"material")
            result = scan_pak(pak)
            census = result["player_assembly_slot_census"]
            self.assertEqual(census["model_count"], 1)
            self.assertEqual(census["valid_model_count"], 1)
            self.assertEqual(census["slot_count"], 2)
            self.assertEqual(census["populated_slot_count"], 1)
            self.assertEqual(census["resource_count"], 1)
            self.assertEqual(census["models"][0]["slots"][0]["name"], "TORSO")

    def test_invalid_assembly_json_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as td:
            pak = Path(td) / "data2.pak"
            import zipfile
            with zipfile.ZipFile(pak, "w") as z:
                z.writestr("models/player/player_tpp_skeleton.model", b'{"slots":[{"slotUid":1}]}')
            result = scan_pak(pak)
            model = result["player_assembly_slot_census"]["models"][0]
            self.assertFalse(model["valid"])
            self.assertGreater(model["errors"].__len__(), 0)
            self.assertEqual(result["player_assembly_slot_census"]["invalid_model_count"], 1)

    def test_validate_assembly_json_rejects_duplicate_slot_uids(self):
        document = {"slots": [{"slotUid": 1}, {"slotUid": 1}]}
        errors = validate_assembly_json(document)
        self.assertTrue(any("duplicate slot UID" in error for error in errors))

    def test_report_output_rejects_known_game_directory(self):
        with self.assertRaises(ValueError):
            _safe_report_path(Path(r"E:\SteamLibrary\steamapps\common\Dying Light 2") / "player_census.json")

    def test_report_output_accepts_project_report_directory(self):
        path = _safe_report_path(Path(__file__).parents[1] / "report" / "test.json")
        self.assertEqual(path.name, "test.json")

    def test_config_has_safe_disabled_defaults(self):
        cfg = load_config(Path(__file__).parents[1] / "config" / "player_shader.json")
        self.assertFalse(cfg["runtime_hook"]["enabled"])
        self.assertTrue(cfg["fallback"]["keep_stock_material"])
        self.assertFalse(cfg["effects"]["outline"])

    def test_mishty_pbr_config_records_audited_channel_semantics(self):
        cfg = load_config(Path(__file__).parents[1] / "config" / "mishty_pbr.json")
        self.assertFalse(cfg["safety"]["runtime_hook_enabled"])
        self.assertFalse(cfg["safety"]["allow_memory_write"])
        self.assertFalse(cfg["safety"]["modify_game_files"])
        self.assertTrue(cfg["channels"]["normal"]["flip_green"])
        self.assertEqual(cfg["channels"]["roughness"]["source_channel"], "R")
        self.assertFalse(cfg["channels"]["roughness"]["invert"])
        self.assertEqual(cfg["channels"]["ao"]["source_channel"], "B")
        self.assertFalse(cfg["channels"]["ao"]["bake_into_base_color"])
        self.assertTrue(cfg["channels"]["fresnel"]["preserve_stock"])
        self.assertTrue(cfg["material_slots"]["known_semantic_mismatch"])
        self.assertFalse(cfg["validation"]["use_blender_screenshot_as_pbr_truth"])


if __name__ == "__main__":
    unittest.main()
