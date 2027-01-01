"""Read exported DL2 glTF animation channels and produce a safe retarget report."""
from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any


def _glb_json(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 12 or data[:4] != b"glTF":
        raise ValueError(f"not a GLB: {path}")
    pos = 12
    while pos + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, pos)
        start = pos + 8
        end = start + length
        if end > len(data):
            raise ValueError(f"GLB chunk runs past file: {path}")
        if kind == 0x4E4F534A:
            return json.loads(data[start:end].decode("utf-8").rstrip(" \t\r\n\x00"))
        pos = end
    raise ValueError(f"GLB has no JSON chunk: {path}")


def read_glb_channels(path: Path) -> list[dict[str, Any]]:
    doc = _glb_json(path)
    nodes = doc.get("nodes", [])
    animations = doc.get("animations", [])
    if len(animations) != 1:
        raise ValueError(f"expected one animation in {path}, got {len(animations)}")
    channels: list[dict[str, Any]] = []
    for channel in animations[0].get("channels", []):
        target = channel.get("target", {})
        node_id = target.get("node")
        if not isinstance(node_id, int) or node_id < 0 or node_id >= len(nodes):
            continue
        name = nodes[node_id].get("name")
        if not name:
            continue
        channels.append({"node": name, "path": target.get("path", ""), "sampler": channel.get("sampler")})
    return channels


def _coverage(channels: list[dict[str, Any]], required: list[str]) -> dict[str, Any]:
    names = {c["node"] for c in channels}
    return {
        "required": required,
        "present": [name for name in required if name in names],
        "missing": [name for name in required if name not in names],
    }


def build_channel_report(plan: dict[str, Any], clips: dict[str, Path]) -> dict[str, Any]:
    if plan.get("status") != "plan_ready_no_geometry_warp":
        raise ValueError("retarget plan is not approved")
    joint_channels = plan.get("joint_channels", {})
    twist_channels = plan.get("twist_channels", {})
    fingers = plan.get("finger_chains", {})
    finger_roots = [chain["dl2"][0] for chain in fingers.values()]
    required_joints = sorted(set(joint_channels.values()))
    required_twist = sorted(set(twist_channels.values()))
    required_finger = sorted(set(finger_roots))
    result: dict[str, Any] = {
        "schema": "dl2-animation-channel-report/1.0",
        "model_id": plan["model_id"],
        "status": "channels_parsed_geometry_untouched",
        "geometry_guard": {
            "apply_animation_to_geometry": False,
            "preserve_native_bind": True,
            "fit_geometry_to_stock_skeleton": False,
            "package_allowed": False,
        },
        "required_channels": {
            "joint_channels": required_joints,
            "twist_channels": required_twist,
            "finger_roots": required_finger,
        },
        "clips": {},
    }
    for name, path in clips.items():
        channels = read_glb_channels(Path(path))
        result["clips"][name] = {
            "path": str(Path(path)),
            "channel_count": len(channels),
            "node_count": len({c["node"] for c in channels}),
            "paths": sorted({c["path"] for c in channels}),
            "joint_coverage": _coverage(channels, required_joints),
            "twist_coverage": _coverage(channels, required_twist),
            "finger_root_coverage": _coverage([c for c in channels if c['path']=='rotation'], [s + f for s in ('l_', 'r_') for f in required_finger]),
            "hand_channels_present": [
                b for b in ("l_hand", "r_hand", "l_handholder", "r_handholder")
                if b in {c["node"] for c in channels}
            ],
        }
    return result


def write_report(plan_path: Path, clip_map: dict[str, Path], output: Path) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    report = build_channel_report(plan, clip_map)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    root = Path(__file__).parents[1]
    fpp = root.parent / "work" / "animation_exports" / "player_fpp" / "m_fpp_1hs_balancing_run_f.glb"
    tpp = root.parent / "work" / "animation_exports" / "player_tpp" / "m_tpp_1h_crouch_idle.glb"
    report = write_report(
        root / "report" / "model_first_retarget_mishty.json",
        {"fpp_sample": fpp, "tpp_sample": tpp},
        root / "report" / "model_first_animation_channels_mishty.json",
    )
    print(json.dumps({"status": report["status"], "clips": list(report["clips"])}, ensure_ascii=False))
