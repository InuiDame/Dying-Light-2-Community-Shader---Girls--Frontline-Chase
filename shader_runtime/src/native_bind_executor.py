"""Prepare a safe Blender execution contract for model-first retargeting.

The contract is intentionally separate from the legacy geometry-fit scripts. It
can be consumed by a Blender-side executor, but this module itself only builds
and validates paths and animation-only constraints.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _project_path(root: Path, relative: str) -> str:
    return str((root / relative).resolve())


def build_execution_contract(
    adaptation: dict[str, Any], retarget: dict[str, Any], *, project_root: Path | None = None
) -> dict[str, Any]:
    if adaptation.get("model_id") != retarget.get("model_id"):
        raise ValueError("adaptation and retarget model IDs do not match")
    geometry = adaptation.get("geometry_policy", {})
    if geometry.get("preserve_native_proportions") is not True:
        raise ValueError("native proportions must be preserved")
    if geometry.get("fit_geometry_to_stock_skeleton") is not False:
        raise ValueError("stock geometry fitting is forbidden")
    if retarget.get("status") != "plan_ready_no_geometry_warp":
        raise ValueError("retarget plan is not approved for execution")

    root = (project_root or Path(__file__).parents[1]).resolve()
    stable = _project_path(root, "../work/output/Mishty_styled.blend")
    output = _project_path(root, "../work/output/model_first/Mishty_native_bind_retarget.blend")
    report = _project_path(root, "report/model_first_pose_mishty.json")
    finger_roots = [
        "finger10", "finger20", "finger30", "finger40",
        "finger01",
    ]
    return {
        "schema": "dl2-native-bind-execution/1.0",
        "model_id": adaptation["model_id"],
        "mode": "native_bind_animation_only",
        "inputs": {
            "adaptation": _project_path(root, "config/model_adaptation_mishty.json"),
            "retarget_plan": _project_path(root, "report/model_first_retarget_mishty.json"),
            "stable_blend": stable,
            "source_role": "native_model_bind_and_animation_channels",
        },
        "outputs": {
            "blend": output,
            "pose_report": report,
            "package_allowed": False,
        },
        "geometry": {
            "preserve_native_mesh_vertices": True,
            "preserve_native_joint_lengths": True,
            "fit_geometry_to_stock_skeleton": False,
            "stock_mesh_as_shape_target": False,
            "global_scale": False,
        },
        "animation": {
            "retarget_channels": True,
            "required_finger_roots": finger_roots,
            "twist_channels": retarget["twist_channels"],
            "joint_channels": retarget["joint_channels"],
            "apply_segment_ratios_to_geometry": False,
            "apply_segment_ratios_to": "local_joint_frames_and_animation_timing",
        },
        "weapon_attachment": {
            "mode": "native_hand_pose_calibration",
            "handholder_scale": False,
            "weapon_scale": False,
            "allow_translation_only": True,
        },
        "safety": {
            "preserve_stable_version": True,
            "require_pose_report_before_package": True,
            "do_not_modify_stock_mesh": True,
            "do_not_modify_npc_animation": True,
            "do_not_modify_weapon_geometry": True,
            "no_geometry_warp_fallback": True,
        },
    }


def write_contract(adaptation_path: Path, retarget_path: Path, output_path: Path) -> dict[str, Any]:
    root = Path(__file__).parents[1]
    contract = build_execution_contract(
        load_json(adaptation_path), load_json(retarget_path), project_root=root
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(contract, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return contract


if __name__ == "__main__":
    root = Path(__file__).parents[1]
    output = root / "report" / "model_first_execution_contract_mishty.json"
    write_contract(
        root / "config" / "model_adaptation_mishty.json",
        root / "report" / "model_first_retarget_mishty.json",
        output,
    )
    print(output)
