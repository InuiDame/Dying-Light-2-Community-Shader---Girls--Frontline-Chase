"""Static x64 RIP-relative string reference indexing, read-only only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

try:
    from .pe_diagnostic import PEFormatError, _PEReader
    from .string_candidates import scan_bytes
except ImportError:  # direct script execution
    from pe_diagnostic import PEFormatError, _PEReader
    from string_candidates import scan_bytes


def _in_ranges(offset: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= offset < end for start, end in ranges)


def find_rip_relative_references(
    data: bytes,
    target_offsets: Iterable[int],
    code_ranges: list[tuple[int, int]],
) -> list[dict[str, Any]]:
    """Find LEA/MOV RIP-relative references to raw file offsets.

    This is a conservative byte-pattern index. It does not disassemble, map
    virtual addresses, infer call sites, or claim that a reference is hookable.
    """
    targets = set()
    for target in target_offsets:
        if target < 0 or target >= len(data):
            raise ValueError(f"target offset outside file: {target}")
        targets.add(target)
    results: list[dict[str, Any]] = []
    for offset in range(max(0, len(data) - 6)):
        if not _in_ranges(offset, code_ranges):
            continue
        kind = None
        instruction_length = 7
        if data[offset:offset + 3] == b"\x48\x8d\x0d":
            kind = "lea_rip_relative"
        elif data[offset:offset + 3] == b"\x48\x8b\x0d":
            kind = "mov_rip_relative"
        if kind is None or offset + instruction_length > len(data):
            continue
        displacement = int.from_bytes(data[offset + 3:offset + 7], "little", signed=True)
        target = offset + instruction_length + displacement
        if target not in targets:
            continue
        results.append({
            "instruction_offset": offset,
            "target_offset": target,
            "kind": kind,
            "displacement": displacement,
            "bytes": data[offset:offset + instruction_length].hex(" "),
            "no_hook_claim": True,
        })
    return results


def scan_module_references(path: str | Path, min_length: int = 6) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    strings = scan_bytes(data, min_length)["candidates"]
    try:
        reader = _PEReader(data)
        code_ranges = [
            (section["raw_offset"], section["raw_offset"] + section["raw_size"])
            for section in reader.sections
            if section["name"] in (".text", "CODE")
        ]
        pe_parse = "parsed"
        sections = reader.sections
    except PEFormatError:
        code_ranges = [(0, len(data))]
        pe_parse = "not_pe"
        sections = []
    refs = find_rip_relative_references(data, [item["offset"] for item in strings], code_ranges)
    by_target = {item["offset"]: item for item in strings}
    for ref in refs:
        target = by_target.get(ref["target_offset"])
        if target:
            ref.update({"text": target["text"], "category": target["category"], "encoding": target["encoding"]})
    return {
        "mode": "offline_string_reference_only",
        "module": str(module),
        "size": len(data),
        "pe_parse": pe_parse,
        "sections": sections,
        "code_ranges": code_ranges,
        "candidate_count": len(strings),
        "reference_count": len(refs),
        "references": refs,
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
    parser = argparse.ArgumentParser(description="Offline x64 RIP-relative string reference scan")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_references(path, args.min_length) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
