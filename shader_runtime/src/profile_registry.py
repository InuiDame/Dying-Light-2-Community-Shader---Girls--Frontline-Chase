"""Model-independent community shader/profile registry.

This layer is deliberately separate from any renderer hook. It provides the
stable data contract that a future menu plugin can consume and edit safely.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_registry(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_registry(registry: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("default_model", "active_model", "shader_profiles", "model_profiles", "menu"):
        if key not in registry:
            errors.append(f"missing {key}")
    models = registry.get("model_profiles", {})
    shaders = registry.get("shader_profiles", {})
    if not isinstance(models, dict) or not models:
        errors.append("model_profiles must be a non-empty object")
    if not isinstance(shaders, dict) or "community_pbr" not in shaders:
        errors.append("shader_profiles must contain community_pbr")
    if isinstance(models, dict):
        for key, profile in models.items():
            if not isinstance(profile, dict):
                errors.append(f"model profile {key} must be an object")
                continue
            if profile.get("id") != key:
                errors.append(f"model profile {key} id mismatch")
            for field in ("display_name", "mesh_targets", "adaptation"):
                if field not in profile:
                    errors.append(f"model profile {key} missing {field}")
    return errors


def resolve_active_profile(registry: dict[str, Any], requested: str | None) -> str:
    models = registry["model_profiles"]
    candidate = requested or registry.get("active_model") or registry.get("default_model")
    if candidate not in models:
        candidate = registry["default_model"]
    if candidate not in models:
        raise ValueError("registry has no valid default model profile")
    return candidate
