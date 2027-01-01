"""Build a read-only report for exported DL2 weapon/grip animation clips."""
from __future__ import annotations
import json, struct
from pathlib import Path
from typing import Any


def glb_doc(path: Path) -> tuple[dict[str, Any], bytes]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"not a GLB: {path}")
    pos = 12
    doc = None
    blob = b""
    while pos < len(data):
        size, kind = struct.unpack_from("<II", data, pos)
        chunk = data[pos + 8:pos + 8 + size]
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\x00"))
        elif kind == 0x004E4942:
            blob = chunk
        pos += 8 + size
    if doc is None:
        raise ValueError("missing JSON chunk")
    return doc, blob


def accessor_values(doc: dict[str, Any], blob: bytes, index: int) -> list[tuple[float, ...]]:
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    comp = acc["componentType"]
    typ = acc["type"]
    count = acc["count"]
    n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[typ]
    fmt = {5126: "f", 5123: "H", 5125: "I"}[comp]
    size = struct.calcsize("<" + fmt) * n
    stride = view.get("byteStride", size)
    base = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    out = []
    for i in range(count):
        off = base + i * stride
        out.append(tuple(float(x) for x in struct.unpack_from("<" + fmt * n, blob, off)))
    return out


def angle(a,b):
    import math
    cosine=abs(math.sumprod(a,b))/(math.hypot(*a)*math.hypot(*b))
    return math.degrees(2*math.acos(min(1,cosine)))


def clip_report(path: Path) -> dict[str, Any]:
    doc, blob = glb_doc(path)
    nodes = doc.get("nodes", [])
    anim = doc.get("animations", [{}])[0]
    channels = []
    motion = {}
    times = set()
    for c in anim.get("channels", []):
        target = c.get("target", {})
        ni = target.get("node")
        if not isinstance(ni, int) or ni >= len(nodes):
            continue
        name = nodes[ni].get("name", "")
        path_name = target.get("path", "")
        channels.append((name, path_name))
        s = anim.get("samplers", [])[c.get("sampler", 0)]
        times.update(t[0] for t in accessor_values(doc, blob, s['input']))
        vals = accessor_values(doc, blob, s["output"])
        if name not in motion:
            motion[name] = {}
        if vals:
            spans = [max(v[k] for v in vals) - min(v[k] for v in vals) for k in range(len(vals[0]))]
            motion[name][path_name] = {"samples": len(vals), "span": spans}
    names = {n for n, _ in channels}
    fingers = sorted(n for n in names if "finger" in n.lower())
    return {
        "file": str(path),
        "frames": len(times),
        "channel_count": len(channels),
        "finger_channels": fingers,
        "handholder_channels": sorted(names & {'l_handholder','r_handholder'}),
        "finger_root_channels": [n for n in fingers if any(n.endswith(x) for x in ("finger01", "finger10", "finger20", "finger30", "finger40"))],
        "motion": {k: v for k, v in motion.items() if "finger" in k.lower() or "handholder" in k.lower() or k.endswith("_hand")},
    }


def main() -> None:
    root = Path(__file__).parents[2]
    folders = {
        "weapon": root / "work" / "animation_exports" / "weapon",
        "reload": root / "work" / "animation_exports" / "reload",
    }
    report = {
        "schema": "dl2-weapon-grip-channel-report/1.0",
        "source_pack": "player_anims_pc.rpack",
        "source_format": "Anim2 -> GLB",
        "geometry_modified": False,
        "handholder_scale_modified": False,
        "weapon_geometry_modified": False,
        "clips": [],
    }
    for category, folder in folders.items():
        for path in sorted(folder.glob("*.glb")):
            item = clip_report(path)
            item["category"] = category
            report["clips"].append(item)
    report["summary"] = {
        "exported_clips": len(report["clips"]),
        "clips_with_handholders": sum(bool(x["handholder_channels"]) for x in report["clips"]),
        "clips_with_all_30_finger_channels": sum(len(x["finger_channels"]) >= 30 for x in report["clips"]),
        "clips_with_finger_root_channels": sum(bool(x["finger_root_channels"]) for x in report["clips"]),
        "note": "These are real player weapon/reload clips. AnimGraph selects/blends them; the clips already contain handholder and finger TRS channels.",
    }
    out = root / "shader_runtime" / "report" / "weapon_grip_channels_mishty.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
