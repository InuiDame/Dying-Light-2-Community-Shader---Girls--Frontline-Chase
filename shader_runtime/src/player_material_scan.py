"""Offline-only DL2 player material/resource census.

This module never opens the game process and never patches files. It produces
an evidence report for a future runtime hook.  Assembly JSON is treated as
untrusted input: malformed or unexpectedly shaped slot data is reported and
never used to drive a write or runtime action.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any


PLAYER_MATERIAL_TOKENS = (
    "player_default_torso",
    "player_hands",
    "player_forearm",
    "player_default_gloves",
)
PLAYER_ASSEMBLY_TOKENS = (
    "models/player/player_tpp_skeleton.model",
    "models/player/player_fpp_skeleton.model",
    "models/player/player_outfit_pilgrim_a_tpp.model",
    "models/player/player_outfit_pilgrim_a_fpp.model",
)
EXPLICIT_NPC_EXCLUSIONS = (
    "sh_npc_aiden",
    "npc_aiden_hair",
    "man_tpp_biomarker_b",
)
MAX_ASSEMBLY_JSON_BYTES = 8 * 1024 * 1024
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT_ROOT = PROJECT_ROOT / "report"
# The known installation path is rejected so an offline report cannot silently
# overwrite the game tree. Callers may still choose another safe output folder.
KNOWN_GAME_ROOTS = (
    Path(r"E:\SteamLibrary\steamapps\common\Dying Light 2"),
)


def classify_player_resource(name: str) -> str:
    normalized = name.replace("\\", "/").lower()
    basename = normalized.rsplit("/", 1)[-1]
    if any(token in basename for token in EXPLICIT_NPC_EXCLUSIONS):
        return "excluded_shared_or_npc"
    if normalized.endswith(".mat") and any(token in normalized for token in PLAYER_MATERIAL_TOKENS):
        return "player_material"
    if normalized in PLAYER_ASSEMBLY_TOKENS:
        return "player_assembly"
    return "non_player_or_unknown"


def _is_int(value: Any) -> bool:
    """Return true for JSON integers, but not bool (a Python int subclass)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_resource(resource: Any, where: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(resource, dict):
        return [f"{where}: resource must be an object"]
    if not _non_empty_string(resource.get("name")):
        errors.append(f"{where}.name: expected non-empty string")
    if "selected" in resource and not isinstance(resource["selected"], bool):
        errors.append(f"{where}.selected: expected boolean")
    if "layoutId" in resource and not _is_int(resource["layoutId"]):
        errors.append(f"{where}.layoutId: expected integer")
    if "materialsData" in resource:
        materials = resource["materialsData"]
        if not isinstance(materials, list):
            errors.append(f"{where}.materialsData: expected array")
        else:
            numbers: set[int] = set()
            for index, material in enumerate(materials):
                mwhere = f"{where}.materialsData[{index}]"
                if not isinstance(material, dict):
                    errors.append(f"{mwhere}: material must be an object")
                    continue
                number = material.get("number")
                if not _is_int(number) or number <= 0:
                    errors.append(f"{mwhere}.number: expected positive integer")
                elif number in numbers:
                    errors.append(f"{mwhere}.number: duplicate material number {number}")
                else:
                    numbers.add(number)
                if not _non_empty_string(material.get("name")):
                    errors.append(f"{mwhere}.name: expected non-empty string")
    return errors


def validate_assembly_json(document: Any) -> list[str]:
    """Validate the small JSON schema needed for an assembly slot census.

    This is deliberately strict about slot identity and resource containers,
    while allowing unrelated game fields to evolve.  It only returns errors;
    callers decide whether to include a record in a report.
    """
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["root: expected JSON object"]
    slots = document.get("slots")
    if not isinstance(slots, list):
        return ["slots: expected JSON array"]
    seen_uids: set[int] = set()
    for index, slot in enumerate(slots):
        where = f"slots[{index}]"
        if not isinstance(slot, dict):
            errors.append(f"{where}: expected object")
            continue
        uid = slot.get("slotUid")
        if not _is_int(uid) or uid < 0:
            errors.append(f"{where}.slotUid: expected non-negative integer")
        elif uid in seen_uids:
            errors.append(f"{where}.slotUid: duplicate slot UID {uid}")
        else:
            seen_uids.add(uid)
        if not _non_empty_string(slot.get("name")):
            errors.append(f"{where}.name: expected non-empty string")
        if not isinstance(slot.get("filterText"), str):
            errors.append(f"{where}.filterText: expected string")
        for field in ("tagsBits", "shadowMaps"):
            if not _is_int(slot.get(field)) or slot[field] < 0:
                errors.append(f"{where}.{field}: expected non-negative integer")
        mesh = slot.get("meshResources")
        if not isinstance(mesh, dict):
            errors.append(f"{where}.meshResources: expected object")
            continue
        resources = mesh.get("resources")
        if not isinstance(resources, list):
            errors.append(f"{where}.meshResources.resources: expected array")
            continue
        for resource_index, resource in enumerate(resources):
            errors.extend(_validate_resource(resource, f"{where}.meshResources.resources[{resource_index}]"))
    return errors


def _slot_summary(slot: dict[str, Any]) -> dict[str, Any]:
    resources = slot["meshResources"]["resources"]
    return {
        "slot_uid": slot["slotUid"],
        "name": slot["name"],
        "filter_text": slot["filterText"],
        "tags_bits": slot["tagsBits"],
        "shadow_maps": slot["shadowMaps"],
        "resource_count": len(resources),
        "resources": [
            {
                "name": resource["name"],
                "selected": resource.get("selected"),
                "material_names": [m["name"] for m in resource.get("materialsData", [])],
            }
            for resource in resources
        ],
    }


def _scan_assembly_json(path: str, payload: bytes) -> dict[str, Any]:
    """Parse one model entry without allowing malformed JSON to abort a scan."""
    result: dict[str, Any] = {"path": path, "valid": False, "errors": [], "slot_count": 0, "populated_slot_count": 0, "slots": []}
    if len(payload) > MAX_ASSEMBLY_JSON_BYTES:
        result["errors"] = [f"payload exceeds {MAX_ASSEMBLY_JSON_BYTES} bytes"]
        return result
    try:
        document = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        result["errors"] = [f"invalid JSON: {exc.msg if isinstance(exc, json.JSONDecodeError) else str(exc)}"]
        return result
    errors = validate_assembly_json(document)
    result["errors"] = errors
    if errors:
        return result
    slots = sorted(document["slots"], key=lambda slot: (slot["slotUid"], slot["name"]))
    result["valid"] = True
    result["slot_count"] = len(slots)
    result["populated_slot_count"] = sum(bool(slot["meshResources"]["resources"]) for slot in slots)
    result["slots"] = [_slot_summary(slot) for slot in slots]
    return result


def scan_pak(path: Path) -> dict[str, Any]:
    """Scan a ZIP-compatible .pak and return a deterministic census."""
    assemblies: list[str] = []
    materials: list[str] = []
    assembly_reports: list[dict[str, Any]] = []
    unknown_count = 0
    excluded_count = 0
    with zipfile.ZipFile(path, "r") as pak:
        for info in pak.infolist():
            kind = classify_player_resource(info.filename)
            if kind == "player_assembly":
                assemblies.append(info.filename)
                if info.file_size > MAX_ASSEMBLY_JSON_BYTES:
                    assembly_reports.append({
                        "path": info.filename,
                        "valid": False,
                        "errors": [f"payload exceeds {MAX_ASSEMBLY_JSON_BYTES} bytes"],
                        "slot_count": 0,
                        "populated_slot_count": 0,
                        "slots": [],
                    })
                else:
                    assembly_reports.append(_scan_assembly_json(info.filename, pak.read(info)))
            elif kind == "player_material":
                materials.append(info.filename)
            elif kind == "excluded_shared_or_npc":
                excluded_count += 1
            else:
                unknown_count += 1
    assembly_reports.sort(key=lambda report: report["path"])
    valid_reports = [report for report in assembly_reports if report["valid"]]
    all_slots = [slot for report in valid_reports for slot in report["slots"]]
    slot_census = {
        "model_count": len(assembly_reports),
        "valid_model_count": len(valid_reports),
        "invalid_model_count": len(assembly_reports) - len(valid_reports),
        "slot_count": sum(report["slot_count"] for report in valid_reports),
        "populated_slot_count": sum(report["populated_slot_count"] for report in valid_reports),
        "resource_count": sum(slot["resource_count"] for slot in all_slots),
        "models": assembly_reports,
    }
    return {
        "path": str(path),
        "player_assemblies": sorted(assemblies),
        "player_materials": sorted(materials),
        "excluded_shared_or_npc_count": excluded_count,
        "unknown_count": unknown_count,
        "player_assembly_slot_census": slot_census,
    }


def load_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _safe_report_path(path: Path) -> Path:
    """Reject report destinations inside the game tree or outside a file path."""
    candidate = path.expanduser().resolve()
    for game_root in KNOWN_GAME_ROOTS:
        resolved_root = game_root.expanduser().resolve()
        try:
            candidate.relative_to(resolved_root)
        except ValueError:
            continue
        raise ValueError(f"report output is not allowed inside game directory: {resolved_root}")
    if candidate == candidate.anchor:
        raise ValueError("report output must be a file path")
    return candidate


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Offline DL2 player resource census")
    parser.add_argument("--pak", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config" / "player_shader.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_REPORT_ROOT / "player_census.json")
    args = parser.parse_args()

    try:
        output_path = _safe_report_path(args.out)
    except ValueError as exc:
        parser.error(str(exc))

    report = {
        "mode": "offline_scan_only",
        "config": load_config(args.config),
        "census": scan_pak(args.pak),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
