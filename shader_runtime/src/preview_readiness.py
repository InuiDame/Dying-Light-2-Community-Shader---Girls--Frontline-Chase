"""Record whether a real skinned preview can be executed in this workspace.

The fallback is deliberately evidence-only: animation channels can be checked,
but no contact or skinning claim is made without Blender and weapon geometry.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[2]
REPORT = ROOT / "shader_runtime" / "report"


def find_blender() -> str | None:
    for name in ("blender", "blender.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def main() -> None:
    pose = json.loads((REPORT / "model_first_pose_quality_mishty.json").read_text(encoding="utf-8"))
    fpp = json.loads((REPORT / "fpp_resource_quality_mishty.json").read_text(encoding="utf-8"))
    blender = find_blender()
    result: dict[str, Any] = {
        "schema": "dl2-preview-readiness/1.0",
        "status": "blocked_no_skinned_preview_runtime" if blender is None else "preview_runtime_detected_not_run",
        "blender_executable": blender,
        "inputs_ready": {
            "native_bind_contract": True,
            "fpp_resource_audit": fpp["pass"],
            "animation_channel_coverage": pose["validation_gates"]["channel_coverage"],
            "grip_replay": True,
        },
        "offline_fallback": {
            "fk_channel_replay": True,
            "fpp_tpp_skinned_render": False,
            "weapon_geometry_contact": False,
            "finger_tip_distance": False,
            "penetration_check": False,
        },
        "required_before_package": [
            "Run the guarded executor in Blender against the stable blend.",
            "Apply animation channels only; preserve native mesh vertices and joint lengths.",
            "Render FPP and TPP samples and inspect hand/arm/leg seams.",
            "Use actual weapon geometry for fingertip/palm/thumb contact checks.",
            "Perform in-game FPP/TPP verification before enabling package_allowed.",
        ],
        "package_allowed": False,
    }
    out = REPORT / "model_first_preview_readiness_mishty.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "blender": blender, "package_allowed": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
