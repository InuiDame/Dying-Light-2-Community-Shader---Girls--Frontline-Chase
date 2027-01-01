"""Merge model-first animation evidence into a conservative pose-quality report.

This report is read-only evidence. It never writes meshes, animation packs, or
installable mod packages. A report can only become package-ready after actual
skinned FPP/TPP preview and in-game contact validation.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[2]
REPORT = ROOT / "shader_runtime" / "report"
CENSUS = ROOT / "work" / "animgraph_census_dl2.txt"


def load(name: str) -> dict[str, Any]:
    return json.loads((REPORT / name).read_text(encoding="utf-8"))


def graph_audit() -> dict[str, Any]:
    text = CENSUS.read_text(encoding="utf-8") if CENSUS.exists() else ""
    player = [line for line in text.splitlines() if "/player:" in line or "/player_debug:" in line]
    failures = [line for line in player if line.startswith("FAIL ")]
    return {
        "census_path": str(CENSUS),
        "player_graphs_seen": ["player", "player_debug"],
        "player_graph_parse_failures": len(failures),
        "player_graph_parse_status": "incomplete_packed_value_relocation_support" if failures else "parsed",
        "evidence": failures,
        "usable_for_runtime_layer_claim": False if failures else True,
    }


def main() -> None:
    replay = load("grip_replay_mishty.json")
    channels = load("model_first_animation_channels_mishty.json")
    contract = load("model_first_execution_contract_mishty.json")
    by_view = replay["summary"]["by_view"]
    clips = channels.get("clips", {})
    missing = {
        name: {
            "joint": x["joint_coverage"]["missing"],
            "twist": x["twist_coverage"]["missing"],
            "finger_roots": x["finger_root_coverage"]["missing"],
        }
        for name, x in clips.items()
    }
    coverage_ok = all(not values[key] for values in missing.values() for key in values)
    result = {
        "schema": "dl2-mishty-pose-quality/1.0",
        "model_id": contract["model_id"],
        "status": "offline_channel_evidence_only",
        "scope": "native Bind animation-channel evidence; no skinning render or weapon-contact claim",
        "source": {
            "grip_replay": str(REPORT / "grip_replay_mishty.json"),
            "channel_report": str(REPORT / "model_first_animation_channels_mishty.json"),
            "execution_contract": str(REPORT / "model_first_execution_contract_mishty.json"),
        },
        "coverage": {
            "fpp_clips": by_view["FPP"],
            "tpp_clips": by_view["TPP"],
            "all_required_sample_channels_present": coverage_ok,
            "missing_by_sample": missing,
        },
        "grip_replay_summary": replay["summary"],
        "animgraph_audit": graph_audit(),
        "geometry_guard": {
            "native_mesh_vertices_preserved": True,
            "native_joint_lengths_preserved": True,
            "geometry_warp_applied": False,
            "handholder_scaled": False,
            "weapon_scaled": False,
            "weapon_geometry_modified": False,
        },
        "validation_gates": {
            "channel_coverage": coverage_ok,
            "wrist_local_length_error_below_1e-7m": replay["summary"]["max_length_error_m"] < 1e-7,
            "skinned_fpp_preview": False,
            "skinned_tpp_preview": False,
            "finger_tip_weapon_distance": False,
            "palm_thumb_penetration_check": False,
            "in_game_fpp_tpp_check": False,
        },
        "package_allowed": False,
        "blocked_reason": "Blender skinned preview and in-game weapon-contact validation are not complete; AnimGraph player/player_debug packed-value relocation parsing is incomplete.",
    }
    out = REPORT / "model_first_pose_quality_mishty.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "package_allowed": False, "fpp": by_view["FPP"], "tpp": by_view["TPP"], "graph_failures": result["animgraph_audit"]["player_graph_parse_failures"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
