"""Read-only x64 relative CALL/JMP target index."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from .pe_diagnostic import PEFormatError, _PEReader
    from .pe_function_table import parse_runtime_functions, map_offset_to_function
    from .string_references import scan_module_references
except ImportError:  # direct script execution
    from pe_diagnostic import PEFormatError, _PEReader
    from pe_function_table import parse_runtime_functions, map_offset_to_function
    from string_references import scan_module_references


def _in_ranges(offset: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= offset < end for start, end in ranges)


def find_relative_targets(data: bytes, code_ranges: list[tuple[int, int]]) -> list[dict[str, Any]]:
    results = []
    for offset in range(len(data)):
        if not _in_ranges(offset, code_ranges):
            continue
        opcode = data[offset]
        if opcode in (0xE8, 0xE9) and offset + 5 <= len(data):
            displacement = int.from_bytes(data[offset + 1:offset + 5], "little", signed=True)
            target = offset + 5 + displacement
            kind = "call_rel32" if opcode == 0xE8 else "jmp_rel32"
            if 0 <= target < len(data):
                results.append({"instruction_offset": offset, "target_offset": target, "kind": kind, "displacement": displacement, "bytes": data[offset:offset + 5].hex(" "), "no_hook_claim": True})
        elif opcode == 0xEB and offset + 2 <= len(data):
            displacement = int.from_bytes(data[offset + 1:offset + 2], "little", signed=True)
            target = offset + 2 + displacement
            if 0 <= target < len(data):
                results.append({"instruction_offset": offset, "target_offset": target, "kind": "jmp_rel8", "displacement": displacement, "bytes": data[offset:offset + 2].hex(" "), "no_hook_claim": True})
    return results


def scan_module_targets(path: str | Path, min_length: int = 6) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    reader = _PEReader(data)
    text = next((section for section in reader.sections if section["name"] == ".text"), None)
    if text is None:
        ranges = []
    else:
        ranges = [(text["raw_offset"], text["raw_offset"] + text["raw_size"])]
    targets = find_relative_targets(data, ranges)
    functions: list[dict[str, int]] = []
    rva, size = reader.directory(3)
    if rva and size:
        functions = parse_runtime_functions(data, reader.rva_to_offset(rva), size)
    base_rva = text["virtual_address"] if text else 0
    base_raw = text["raw_offset"] if text else 0
    for item in targets:
        item["target_in_code"] = _in_ranges(item["target_offset"], ranges)
        item["target_function"] = None
        if text and item["target_in_code"]:
            target_rva = base_rva + item["target_offset"] - base_raw
            item["target_rva"] = target_rva
            item["target_function"] = map_offset_to_function(target_rva, functions, [(base_rva, text["virtual_size"])])
    refs = scan_module_references(module, min_length)["references"]
    relevant = [item for item in targets if any(abs(item["instruction_offset"] - ref["instruction_offset"]) <= 64 for ref in refs)]
    return {
        "mode": "offline_relative_call_target_only",
        "module": str(module),
        "code_range_count": len(ranges),
        "target_count": len(targets),
        "relevant_target_count": len(relevant),
        "targets_near_string_references": relevant,
        "hook_signatures": [],
        "no_hook_claim": True,
        "safety": {"read_bytes_only": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline relative call/jump target scan")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_targets(path, args.min_length) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
