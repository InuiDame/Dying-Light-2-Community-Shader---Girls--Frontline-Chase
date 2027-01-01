import json
import tempfile
import unittest
from pathlib import Path

from src.profile_registry import load_registry, validate_registry, resolve_active_profile


class ProfileRegistryTests(unittest.TestCase):
    def test_registry_has_model_independent_shader_and_mishty_profile(self):
        root = Path(__file__).parents[1]
        registry = load_registry(root / "config" / "community_profiles.json")
        self.assertEqual(validate_registry(registry), [])
        self.assertIn("community_pbr", registry["shader_profiles"])
        self.assertIn("mishty_01", registry["model_profiles"])

    def test_active_profile_falls_back_to_default(self):
        root = Path(__file__).parents[1]
        registry = load_registry(root / "config" / "community_profiles.json")
        self.assertEqual(resolve_active_profile(registry, "missing"), "mishty_01")

    def test_invalid_duplicate_is_rejected(self):
        registry = {
            "default_model": "a",
            "active_model": "a",
            "shader_profiles": {"s": {}},
            "model_profiles": {"a": {"id": "b"}},
            "menu": {"settings": []},
        }
        errors = validate_registry(registry)
        self.assertTrue(any("id" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
