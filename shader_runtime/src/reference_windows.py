"""Read-only byte-window inspection around static reference offsets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from .reference_clusters import analyze_module
    from .string_references import scan_module_references
except ImportError:  # direct script execution
    from reference_clusters import analyze_module
    from string_references import scan_module_references


def inspect_reference_window(data: bytes, offset: int, window: int = 64) -> dict[str, Any]:
    if offset < 0 or offset >= len(data):
        raise ValueError("reference offset outside file")
    if window < 0:
        raise ValueError("window must be non-negative")
    start = max(0, offset - window)
    end = min(len(data), offset + 7 + window)
    raw = data[start:end]
    hints: list[str] = []
    for index in range(max(0, start), max(start, end - 4)):
        opcode = data[index]
        if opcode == 0xE8 and index + 5 <= end:
            hints.append("call_rel32")
        elif opcode == 0xE9 and index + 5 <= end:
            hints.append("jmp_rel32")
        elif opcode == 0xEB and index + 2 <= end:
            hints.append("jmp_rel8")
        elif opcode in (0x74, 0x75, 0x7C, 0x7D) and index + 2 <= end:
            hints.append("conditional_branch_rel8")
    return {
        "reference_offset": offset,
        "window_start": start,
        "window_end": end,
        "window_size": end - start,
        "bytes": raw.hex(" "),
        "control_flow_hints": sorted(set(hints)),
        "no_hook_claim": True,
    }


def scan_module_windows(path: str | Path, min_length: int = 6, window: int = 64) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    references = scan_module_references(module, min_length)["references"]
    windows = []
    for reference in references:
        item = inspect_reference_window(data, reference["instruction_offset"], window)
        item.update({
            "target_offset": reference["target_offset"],
            "kind": reference["kind"],
            "text": reference.get("text", ""),
            "category": reference.get("category", "unknown"),
        })
        windows.append(item)
    return {
        "mode": "offline_reference_window_only",
        "module": str(module),
        "reference_count": len(references),
        "window_count": len(windows),
        "windows": windows,
        "hook_signatures": [],
        "no_hook_claim": True,
        "safety": {
            "read_bytes_only": True,
            "no_module_load": True,
            "no_process_access": True,
            "no_memory_write": True,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline reference byte-window inspection")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--window", type=int, default=64)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_windows(path, args.min_length, args.window) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
