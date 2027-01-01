"""Generate a model-first calibration report without modifying Blender or game files.

It compares native Mishty joint distances with DL2 animation anchors. The
report is an input to a future retarget bake; it does not warp geometry.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def _dl2_heads(path: Path) -> dict[str, list[float]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {bone["name"]: bone["head"] for bone in data["bones"]}


def _mmd_bones(path: Path) -> dict[str, dict[str, Any]]:
    return {bone["name"]: bone for bone in json.loads(path.read_text(encoding="utf-8"))}


def build_report(mmd_path: Path, dl2_path: Path, model_id: str) -> dict[str, Any]:
    mmd = _mmd_bones(mmd_path)
    dl2 = _dl2_heads(dl2_path)
    # PMX coordinates are source units. Normalize only for measurement/reporting
    # using the native skeleton extent; this does not change any mesh geometry.
    source_points = [bone["pos"] for bone in mmd.values()]
    native_height = max(p[1] for p in source_points) - min(p[1] for p in source_points)
    native_unit_to_m = 1.80 / native_height if native_height > 1e-9 else None
    chains = [
        ("shoulder", "肩", "腕", "clavicle", "upperarm"),
        ("upperarm", "腕", "ひじ", "upperarm", "forearm"),
        ("forearm", "ひじ", "手首", "forearm", "hand"),
        ("hand", "手首", "人指１", "hand", "handholder"),
        ("thigh", "足", "ひざ", "thigh", "calf"),
        ("calf", "ひざ", "足首", "calf", "foot"),
    ]
    measurements = []
    for side_cn, side in (("左", "l"), ("右", "r")):
        for part, src_a, src_b, dst_a, dst_b in chains:
            sa, sb = side_cn + src_a if False else side_cn + src_a, side_cn + src_b
            # The source chain uses the exact MMD names above.
            if sa not in mmd or sb not in mmd:
                measurements.append({"side": side, "part": part, "status": "missing_source"})
                continue
            da, db = side + "_" + dst_a, side + "_" + dst_b
            if da not in dl2 or db not in dl2:
                measurements.append({"side": side, "part": part, "status": "missing_target"})
                continue
            source_native = _dist(mmd[sa]["pos"], mmd[sb]["pos"])
            source = source_native * native_unit_to_m if native_unit_to_m else None
            target = _dist(dl2[da], dl2[db])
            measurements.append({
                "side": side,
                "part": part,
                "source_native_units": round(source_native, 6),
                "source_native_length_m": round(source, 6) if source else None,
                "target_animation_units_m": round(target, 6),
                "ratio_target_over_native_m": round(target / source, 6) if source else None,
                "status": "measured",
            })
    return {
        "schema": "dl2-model-first-calibration/1.0",
        "model_id": model_id,
        "mode": "read_only_measurement",
        "geometry_action": "none",
        "native_bind_is_authoritative": True,
        "native_height_source_units": round(native_height, 6),
        "native_unit_to_m": round(native_unit_to_m, 8) if native_unit_to_m else None,
        "measurements": measurements,
        "rules": {
            "do_not_scale_root": True,
            "do_not_scale_handholder": True,
            "do_not_scale_weapon": True,
            "retarget_animation_channels": True,
            "reject_geometry_warp": True,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mmd", type=Path, required=True)
    ap.add_argument("--dl2", type=Path, required=True)
    ap.add_argument("--model-id", default="mishty_01")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    result = build_report(args.mmd, args.dl2, args.model_id)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
