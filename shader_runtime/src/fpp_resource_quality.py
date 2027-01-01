"""Conservative read-only audit of the current FPP limb assembly candidate."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[2]
AUDIT = ROOT / "work" / "output" / "fpp_limb_audit_latest.json"

EXPECTED = {
    "player_fpp_skeleton.model": {
        "ARMS": ["player_forearm_left_long_fpp.msh"],
        "ARMS_PART_1": ["player_forearm_right_long_fpp.msh"],
        "PLAYER_GLOVES": ["player_hands_fpp_a.msh"],
    },
    "player_outfit_pilgrim_a_fpp.model": {
        "ARMS": ["player_forearm_left_long_fpp.msh"],
        "ARMS_PART_1": ["player_forearm_right_long_fpp.msh"],
        "PLAYER_GLOVES": ["player_hands_fpp_a.msh"],
    },
}


def load() -> dict[str, Any]:
    return json.loads(AUDIT.read_text(encoding="utf-8"))


def main() -> None:
    source = load()
    models: dict[str, Any] = {}
    failures: list[str] = []
    for item in source["models"]:
        name = item["path"].split("/")[-1]
        populated = {slot["name"]: [res["name"] for res in slot["resources"]] for slot in item["populated_limb_slots"]}
        expected = EXPECTED.get(name)
        if expected is not None:
            for slot, resources in expected.items():
                if populated.get(slot) != resources:
                    failures.append(f"{name}:{slot}: expected {resources}, got {populated.get(slot, [])}")
        models[name] = {
            "populated_slots": populated,
            "empty_hand_slots": [slot["name"] for slot in item["limb_slots"] if not slot["resources"] and "HAND" in slot["name"]],
            "stock_mesh_hits": [x for x in source["stock_mesh_hits"] if x["path"] == item["path"]],
            "stock_material_hits": [x for x in source["stock_material_hits"] if x["path"] == item["path"]],
        }
    result = {
        "schema": "dl2-fpp-resource-quality/1.0",
        "mode": "read_only_resource_audit",
        "source_audit": str(AUDIT),
        "policy": {
            "torso_body_source": "player_default_torso_tpp.msh via TORSO",
            "forearms_source": "ARMS and ARMS_PART_1 only",
            "hands_source": "PLAYER_GLOVES only",
            "stock_hand_slots_cleared": True,
            "weapon_geometry_modified": False,
            "package_generated": False,
        },
        "models": models,
        "stock_hits": {
            "mesh": len(source["stock_mesh_hits"]),
            "material": len(source["stock_material_hits"]),
        },
        "pass": source.get("pass") is True and not failures,
        "failures": failures,
        "limitations": [
            "This is resource-level assembly evidence, not a skinned render.",
            "It does not prove FPP kick/slide visibility in game.",
            "It does not prove weapon contact or finger penetration safety.",
        ],
        "package_allowed": False,
    }
    out = ROOT / "shader_runtime" / "report" / "fpp_resource_quality_mishty.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pass": result["pass"], "stock_mesh_hits": result["stock_hits"]["mesh"], "stock_material_hits": result["stock_hits"]["material"], "package_allowed": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
