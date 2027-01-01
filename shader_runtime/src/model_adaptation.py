"""Model-first adaptation contract.

The model keeps its native proportions and bind geometry. The game animation
channels are retargeted to that bind, rather than deforming the model to match
stock player mesh geometry.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_adaptation(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_adaptation(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = ("schema", "geometry_policy", "animation_policy", "calibration", "safety")
    for key in required:
        if key not in plan:
            errors.append(f"missing {key}")
    geometry = plan.get("geometry_policy", {})
    animation = plan.get("animation_policy", {})
    if geometry.get("preserve_native_proportions") is not True:
        errors.append("native proportions must be preserved")
    if geometry.get("fit_geometry_to_stock_skeleton") is not False:
        errors.append("stock skeleton geometry fitting must be disabled")
    if animation.get("retarget_animation_to_native_bind") is not True:
        errors.append("animation retargeting must target native bind")
    if geometry.get("use_stock_mesh_as_shape_target") is not False:
        errors.append("stock mesh cannot be a shape target")
    return errors


def build_calibration_plan(plan: dict[str, Any]) -> dict[str, Any]:
    errors = validate_adaptation(plan)
    if errors:
        raise ValueError("invalid adaptation plan: " + "; ".join(errors))
    return {
        "geometry_mode": "native_model_bind",
        "animation_mode": "retarget_to_native_bind",
        "sources": ["native_model_geometry", "native_model_bind_pose", "game_animation_channels"],
        "calibration": plan["calibration"],
        "safety": plan["safety"],
    }
