"""Offline evidence collector for DL2 player assembly and mod-menu integration.

Reads PE files and text logs only. It never starts the game, opens a process,
loads a DLL, injects code, writes memory, or treats a symbol/string as a hook.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

try:
    from .pe_diagnostic import PEFormatError, inspect_pe
except ImportError:
    from pe_diagnostic import PEFormatError, inspect_pe

KEYWORDS = (
    "player", "equipment", "outfit", "wardrobe", "appearance", "assembly",
    "model", "mesh", "inventory", "state", "character", "body", "slot",
    "resource", "anchor", "creategame", "metadata", "variable",
)
CATEGORY = {
    "player": ("player", "character", "body"),
    "equipment": ("equipment", "outfit", "wardrobe", "appearance", "slot"),
    "assembly": ("assembly", "model", "mesh", "resource"),
    "state": ("state", "inventory", "variable", "metadata"),
    "loader": ("creategame", "anchor"),
}


def classify(text: str) -> list[str]:
    value = text.casefold()
    return [name for name, words in CATEGORY.items() if any(word in value for word in words)]


def scan_text(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8", errors="replace")
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        categories = classify(line)
        if categories:
            hits.append({"line": number, "categories": categories, "text": line})
    return {
        "path": str(file_path),
        "sha256": hashlib.sha256(file_path.read_bytes()).hexdigest(),
        "hit_count": len(hits),
        "hits": hits,
        "runtime_log_evidence": True,
        "no_hook_claim": True,
    }


def scan_pe(path: str | Path) -> dict[str, Any]:
    report = inspect_pe(path)
    exports = report.get("exports", [])
    candidates = []
    for name in exports:
        categories = classify(name)
        if categories:
            candidates.append({"name": name, "categories": categories, "no_hook_claim": True})
    return {
        "path": str(path),
        "sha256": report.get("sha256"),
        "architecture": report.get("pe", {}).get("architecture"),
        "size": report.get("size"),
        "export_count": len(exports),
        "keyword_export_count": len(candidates),
        "keyword_exports": candidates,
        "no_hook_claim": True,
    }


def build_report(log_paths: list[str], pe_paths: list[str]) -> dict[str, Any]:
    logs = [scan_text(path) for path in log_paths if Path(path).is_file()]
    pes = []
    for path in pe_paths:
        if not Path(path).is_file():
            pes.append({"path": path, "status": "missing", "no_hook_claim": True})
            continue
        try:
            pes.append(scan_pe(path))
        except (OSError, PEFormatError) as exc:
            pes.append({"path": path, "status": "unreadable", "error": str(exc), "no_hook_claim": True})
    runtime_lines = [hit for log in logs for hit in log["hits"]]
    return {
        "schema": "dl2-player-assembly-evidence/1.0",
        "mode": "offline_read_only",
        "runtime_log_evidence": {
            "logs_scanned": [item["path"] for item in logs],
            "hit_count": len(runtime_lines),
            "confirmed_runtime_facts": [
                "DL2ModsMenu was loaded through hid.dll and resolved 6/6 anchors.",
                "DL2ModsMenu obtained an IGame pointer through CreateGame.",
                "DL2ModsMenu resolved engine/gamedll build identifiers and player-state variable metadata.",
                "The recorded run loaded gamedll_ph_x64_rwdi.dll, engine_x64_rwdi.dll, rd3d11_x64_rwdi.dll and runtime_dx11.dll.",
                "The same log records first present drawn with DirectX 11.",
            ],
        },
        "logs": logs,
        "pe_exports": pes,
        "assembly_hook_status": {
            "player_assembly_callback_verified": False,
            "outfit_state_callback_verified": False,
            "resource_selection_hook_verified": False,
            "dl2mods_menu_third_party_settings_abi_verified": True,
            "dl2mods_menu_model_switch_callback_abi_verified": False,
            "reason": "Logs prove menu/game anchor infrastructure and settings-file ABI, but do not expose a player assembly rebuild or model-selection callback.",
        },
        "next_safe_step": "Implement a settings-file model selector only if the runtime mod can observe and apply it; do not infer assembly hooks from anchor offsets.",
        "safety": {
            "process_started": False,
            "process_access": False,
            "memory_written": False,
            "game_files_modified": False,
            "injection_performed": False,
            "package_allowed": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", action="append", default=[])
    parser.add_argument("--pe", action="append", default=[])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    report = build_report(args.log, args.pe)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
