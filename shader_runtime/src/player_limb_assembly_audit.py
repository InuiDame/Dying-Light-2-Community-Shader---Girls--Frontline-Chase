"""Audit player limb assembly references in a DL2 data#.pak.

This is read-only. It reports every populated hand/arm/wrist/glove slot and
flags stock glove/bracer material names that survive a slot redirect.
"""
from __future__ import annotations
import argparse, json, zipfile
from pathlib import Path

MODEL_PATHS = [
    "models/player/player_tpp_skeleton.model",
    "models/player/player_fpp_skeleton.model",
    "models/player/player_outfit_pilgrim_a_tpp.model",
    "models/player/player_outfit_pilgrim_a_fpp.model",
]
KEYWORDS = ("HAND", "GLOVE", "BRACER", "BRACELET", "ARM", "WRIST")
STOCK_TOKENS = ("default_glove", "default_bracer", "bracelet", "bracer")


def audit(pak: Path) -> dict:
    report = {"mode": "read_only_limb_assembly_audit", "pak": str(pak), "models": [], "stock_material_hits": [], "stock_mesh_hits": []}
    with zipfile.ZipFile(pak) as z:
        for path in MODEL_PATHS:
            data = json.loads(z.read(path).decode("utf-8"))
            model = {"path": path, "limb_slots": [], "populated_limb_slots": []}
            for slot in data.get("slots", []):
                name = str(slot.get("name", ""))
                filt = str(slot.get("filterText", ""))
                if not any(k in name.upper() or k.lower() in filt.lower() for k in KEYWORDS):
                    continue
                resources = slot.get("meshResources", {}).get("resources", [])
                rec = {"slot_uid": slot.get("slotUid"), "name": name, "filter_text": filt, "resources": []}
                for res in resources:
                    rn = str(res.get("name", ""))
                    mats = [str(m.get("name", "")) for m in res.get("materialsData", [])]
                    rec["resources"].append({"name": rn, "materials": mats})
                    if rn.startswith("player_") and any(t in rn.lower() for t in STOCK_TOKENS):
                        report["stock_mesh_hits"].append({"path": path, "slot": name, "resource": rn})
                    for mat in mats:
                        if any(t in mat.lower() for t in STOCK_TOKENS):
                            report["stock_material_hits"].append({"path": path, "slot": name, "resource": rn, "material": mat})
                model["limb_slots"].append(rec)
                if resources:
                    model["populated_limb_slots"].append(rec)
            report["models"].append(model)
    report["pass"] = not report["stock_material_hits"] and not report["stock_mesh_hits"]
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pak", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    result = audit(args.pak)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
