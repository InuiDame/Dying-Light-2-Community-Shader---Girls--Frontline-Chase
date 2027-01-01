"""Read-only x64 RUNTIME_FUNCTION table indexing for PE files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from .pe_diagnostic import PEFormatError, _PEReader
    from .string_references import scan_module_references
except ImportError:  # direct script execution
    from pe_diagnostic import PEFormatError, _PEReader
    from string_references import scan_module_references


def parse_runtime_functions(data: bytes, offset: int, size: int) -> list[dict[str, int]]:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError("runtime function directory outside file")
    if size % 12:
        raise ValueError("runtime function directory must be 12-byte aligned")
    result = []
    for position in range(offset, offset + size, 12):
        begin = int.from_bytes(data[position:position + 4], "little")
        end = int.from_bytes(data[position + 4:position + 8], "little")
        unwind = int.from_bytes(data[position + 8:position + 12], "little")
        if begin or end or unwind:
            result.append({"begin_rva": begin, "end_rva": end, "unwind_rva": unwind})
    return result


def map_offset_to_function(offset: int, functions: list[dict[str, int]], ranges: list[tuple[int, int]]) -> dict[str, int] | None:
    for start, end in ranges:
        if start <= offset < start + end:
            # In this helper, callers pass RVA-like offsets and ranges. Keep it
            # explicit and avoid pretending a raw offset is a runtime address.
            for function in functions:
                if function["begin_rva"] <= offset < function["end_rva"]:
                    return function
    return None


def scan_module_functions(path: str | Path, min_length: int = 6) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    reader = _PEReader(data)
    rva, size = reader.directory(3)
    if not rva or not size:
        functions = []
        directory_status = "absent"
    else:
        directory_offset = reader.rva_to_offset(rva)
        functions = parse_runtime_functions(data, directory_offset, size)
        directory_status = "parsed"
    references = scan_module_references(module, min_length)["references"]
    text_section = next((s for s in reader.sections if s["name"] == ".text"), None)
    base_rva = text_section["virtual_address"] if text_section else 0
    base_raw = text_section["raw_offset"] if text_section else 0
    mapped = []
    for reference in references:
        raw_offset = reference["instruction_offset"]
        rva_offset = base_rva + (raw_offset - base_raw) if raw_offset >= base_raw else None
        function = map_offset_to_function(rva_offset, functions, [(base_rva, base_rva + (text_section["virtual_size"] if text_section else 0))]) if rva_offset is not None else None
        mapped.append({
            "instruction_offset": raw_offset,
            "instruction_rva": rva_offset,
            "text": reference.get("text", ""),
            "category": reference.get("category", "unknown"),
            "function": function,
            "no_hook_claim": True,
        })
    return {
        "mode": "offline_pe_function_table_only",
        "module": str(module),
        "directory_status": directory_status,
        "function_count": len(functions),
        "reference_count": len(mapped),
        "references": mapped,
        "hook_signatures": [],
        "no_hook_claim": True,
        "safety": {"read_bytes_only": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline PE RUNTIME_FUNCTION table scan")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_functions(path, args.min_length) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
