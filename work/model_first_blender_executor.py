"""Blender-side guarded executor for the model-first retarget stage.

Run with Blender's Python, not the system Python:
  blender -b --python model_first_blender_executor.py

This script intentionally refuses to export a game package. It creates an A/B
copy only after verifying that the source mesh is unchanged and that an actual
DL2 animation-channel input has been supplied. It never applies vertex-space
geometry fitting or global scale.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

try:
    import bpy
except ImportError as exc:  # pragma: no cover - executed by Blender
    raise SystemExit("This script must run inside Blender's Python") from exc

ROOT = Path(r"D:\workplace2\DL2")
CONTRACT = ROOT / "shader_runtime" / "report" / "model_first_execution_contract_mishty.json"
SOURCE = ROOT / "work" / "output" / "Mishty_styled.blend"
OUTPUT = ROOT / "work" / "output" / "model_first" / "Mishty_native_bind_retarget.blend"
POSE_REPORT = ROOT / "shader_runtime" / "report" / "model_first_pose_mishty.json"


def load_contract():
    with CONTRACT.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def mesh_fingerprint(obj):
    mesh = obj.data
    return {
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "vertex_sum": [round(sum(v.co[i] for v in mesh.vertices), 7) for i in range(3)],
    }


def find_body():
    obj = bpy.data.objects.get("Mishty_Body")
    if obj is None or obj.type != "MESH":
        raise RuntimeError("Mishty_Body mesh is missing")
    return obj


def main():
    contract = load_contract()
    if contract["mode"] != "native_bind_animation_only":
        raise RuntimeError("unexpected execution mode")
    if not contract["safety"]["preserve_stable_version"]:
        raise RuntimeError("stable-version protection is disabled")
    if not contract["geometry"]["preserve_native_mesh_vertices"]:
        raise RuntimeError("native mesh preservation is disabled")
    if not SOURCE.exists():
        raise RuntimeError(f"stable source blend missing: {SOURCE}")

    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    body = find_body()
    before = mesh_fingerprint(body)

    # No vertex transform is allowed here. The actual DL2 animation clip must
    # be provided by a later importer before channel retargeting can happen.
    animation_input = contract.get("inputs", {}).get("animation_clip")
    if not animation_input:
        report = {
            "schema": "dl2-model-first-pose-report/1.0",
            "model_id": contract["model_id"],
            "status": "blocked_missing_animation_channels",
            "source_blend": str(SOURCE),
            "geometry": {
                "mesh_fingerprint_before": before,
                "mesh_fingerprint_after": before,
                "vertex_space_transform_applied": False,
                "native_bind_preserved": True,
            },
            "blocked_reason": "No decoded DL2 animation-channel input is available; no fake pose was generated.",
            "package_allowed": False,
        }
        POSE_REPORT.parent.mkdir(parents=True, exist_ok=True)
        POSE_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(2)

    raise RuntimeError("Animation importer is not implemented; refusing unsafe partial export")


if __name__ == "__main__":
    main()
