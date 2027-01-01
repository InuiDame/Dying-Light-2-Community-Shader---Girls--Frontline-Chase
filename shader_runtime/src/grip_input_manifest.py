"""Inventory decoded animation inputs and detect whether weapon geometry exists."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[2]
EXPORT = ROOT / "work" / "animation_exports"
REPORT = ROOT / "shader_runtime" / "report"
CATEGORIES = ("weapon", "reload", "player_fpp", "player_tpp")


def glb_info(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"not GLB: {path}")
    # JSON chunk starts at 20; enough for inventory and avoids importing Blender.
    import struct
    size, kind = struct.unpack_from("<II", data, 12)
    if kind != 0x4E4F534A:
        raise ValueError(f"missing GLB JSON chunk: {path}")
    doc = json.loads(data[20:20 + size].decode("utf-8").rstrip(" \t\r\n\x00"))
    return {
        "file": str(path),
        "nodes": len(doc.get("nodes", [])),
        "meshes": len(doc.get("meshes", [])),
        "skins": len(doc.get("skins", [])),
        "animations": len(doc.get("animations", [])),
        "has_weapon_geometry": bool(doc.get("meshes")),
    }


def main() -> None:
    categories: dict[str, list[dict[str, Any]]] = {}
    for category in CATEGORIES:
        folder = EXPORT / category
        categories[category] = [glb_info(p) for p in sorted(folder.glob("*.glb"))]
    result = {
        "schema": "dl2-grip-input-manifest/1.0",
        "source": "player_anims_pc.rpack Anim2 -> GLB",
        "categories": categories,
        "summary": {
            "clips": sum(len(v) for v in categories.values()),
            "by_category": {k: len(v) for k, v in categories.items()},
            "clips_with_meshes": sum(x["has_weapon_geometry"] for v in categories.values() for x in v),
            "weapon_geometry_available": any(x["has_weapon_geometry"] for x in categories["weapon"] + categories["reload"]),
        },
        "contact_audit": {
            "status": "blocked_missing_weapon_geometry",
            "can_measure_finger_tip_distance": False,
            "can_measure_palm_thumb_penetration": False,
            "handholder_is_animation_channel_only": True,
        },
        "package_allowed": False,
    }
    out = REPORT / "grip_input_manifest_mishty.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"clips": result["summary"]["clips"], "by_category": result["summary"]["by_category"], "clips_with_meshes": result["summary"]["clips_with_meshes"], "package_allowed": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
