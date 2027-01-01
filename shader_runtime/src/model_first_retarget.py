"""Build a model-first animation retarget plan for the Mishty player model.

This module deliberately produces an animation-channel plan, not a geometry-fit
transform. Native mesh vertices and native bind joint lengths remain unchanged;
DL2 channels are interpreted in the model's local joint frames.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model_adaptation import load_adaptation, validate_adaptation


FINGER_CHAINS = {
    "thumb": {"dl2": ["finger01", "finger02", "finger03"]},
    "index": {"dl2": ["finger10", "finger11", "finger12"]},
    "middle": {"dl2": ["finger20", "finger21", "finger22"]},
    "ring": {"dl2": ["finger30", "finger31", "finger32"]},
    "little": {"dl2": ["finger40", "finger41", "finger42"]},
}

JOINT_CHANNELS = {
    "pelvis": "pelvis",
    "spine": "spine",
    "spine2": "spine2",
    "neck": "neck",
    "head": "head",
    "shoulder_left": "l_clavicle",
    "elbow_left": "l_forearm",
    "wrist_left": "l_hand",
    "shoulder_right": "r_clavicle",
    "elbow_right": "r_forearm",
    "wrist_right": "r_hand",
    "hip_left": "l_thigh",
    "knee_left": "l_calf",
    "ankle_left": "l_foot",
    "hip_right": "r_thigh",
    "knee_right": "r_calf",
    "ankle_right": "r_foot",
}

TWIST_CHANNELS = {
    "left_upperarm_twist": "l_uparmtwist",
    "left_forearm_twist": "l_foretwist",
    "left_forearm_twist_1": "l_foretwist1",
    "right_upperarm_twist": "r_uparmtwist",
    "right_forearm_twist": "r_foretwist",
    "right_forearm_twist_1": "r_foretwist1",
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _measurement_index(calibration: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (item["side"], item["part"]): item
        for item in calibration.get("measurements", [])
    }


def build_retarget_plan(
    adaptation: dict[str, Any], calibration: dict[str, Any]
) -> dict[str, Any]:
    errors = validate_adaptation(adaptation)
    if errors:
        raise ValueError("invalid adaptation plan: " + "; ".join(errors))
    policy = adaptation["animation_policy"]
    geometry = adaptation["geometry_policy"]
    rules = calibration.get("rules", {})
    if not policy.get("retarget_animation_to_native_bind"):
        raise ValueError("retarget_animation_to_native_bind must be enabled")
    if not rules.get("retarget_animation_channels") or not rules.get("reject_geometry_warp"):
        raise ValueError("calibration does not reject geometry warp")
    if not geometry.get("preserve_native_proportions"):
        raise ValueError("native proportions must be preserved")

    measurements = _measurement_index(calibration)
    segment_calibration: dict[str, Any] = {}
    for side in ("l", "r"):
        for part in ("upperarm", "forearm", "hand", "thigh", "calf"):
            item = measurements.get((side, part))
            if item is None:
                raise ValueError(f"missing calibration: {side}/{part}")
            segment_calibration[f"{side}_{part}"] = {
                "native_length_m": item["source_native_length_m"],
                "animation_length_m": item["target_animation_units_m"],
                "ratio_observed": item["ratio_target_over_native_m"],
                "apply_to_geometry": False,
                "use_for": "local_joint_frame_and_animation_timing",
            }

    return {
        "schema": "dl2-model-first-retarget/1.0",
        "model_id": adaptation["model_id"],
        "status": "plan_ready_no_geometry_warp",
        "bind_pose": {
            "source": "mishty_native_pose",
            "authoritative": True,
            "preserve_native_joint_lengths": True,
            "preserve_native_mesh_vertices": True,
        },
        "animation_source": "dl2_player_animation_channels",
        "joint_channels": JOINT_CHANNELS,
        "twist_channels": TWIST_CHANNELS,
        "finger_chains": FINGER_CHAINS,
        "segment_calibration": segment_calibration,
        "weapon_attachment": {
            "mode": "calibrate_to_native_hand_pose",
            "left_hand_channel": "l_hand",
            "right_hand_channel": "r_hand",
            "handholder_scale": False,
            "weapon_scale": False,
            "translation_limit_m": adaptation["calibration"]["max_joint_translation_m"],
            "rotation_limit_deg": adaptation["calibration"]["max_joint_rotation_deg"],
        },
        "geometry_guard": {
            "fit_geometry_to_stock_skeleton": False,
            "use_stock_mesh_as_shape_target": False,
            "allow_global_model_scale": False,
            "allow_handholder_scale": False,
            "allow_weapon_scale": False,
            "reject_if_geometry_warp_required": True,
        },
        "execution_order": adaptation["calibration"]["fit_order"],
        "safety": adaptation["safety"],
    }


def write_plan(adaptation_path: Path, calibration_path: Path, output_path: Path) -> dict[str, Any]:
    plan = build_retarget_plan(load_adaptation(adaptation_path), load_json(calibration_path))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(plan, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return plan


if __name__ == "__main__":
    root = Path(__file__).parents[1]
    output = root / "report" / "model_first_retarget_mishty.json"
    write_plan(
        root / "config" / "model_adaptation_mishty.json",
        root / "report" / "model_first_calibration_mishty.json",
        output,
    )
    print(output)
