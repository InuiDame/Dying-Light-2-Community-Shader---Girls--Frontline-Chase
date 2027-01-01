"""Conservative byte-level control-flow hints for one static function range."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def analyze_function_cfg(data: bytes, begin: int, end: int) -> dict[str, Any]:
    if begin < 0 or end <= begin or end > len(data):
        return {"status": "invalid_range", "range": {"begin": begin, "end": end}, "leaders": [], "blocks": [], "branches": [], "no_hook_claim": True}
    leaders = {begin}
    branches: list[dict[str, Any]] = []
    offset = begin
    while offset < end:
        opcode = data[offset]
        if opcode in (0xE8, 0xE9) and offset + 5 <= end:
            displacement = int.from_bytes(data[offset + 1:offset + 5], "little", signed=True)
            target = offset + 5 + displacement
            kind = "call_rel32" if opcode == 0xE8 else "jmp_rel32"
            if begin <= target < end:
                leaders.add(target)
            if opcode == 0xE9 and offset + 5 < end:
                leaders.add(offset + 5)
            branches.append({"offset": offset, "target": target, "kind": kind, "internal": begin <= target < end})
            offset += 5
            continue
        if opcode == 0xEB and offset + 2 <= end:
            displacement = int.from_bytes(data[offset + 1:offset + 2], "little", signed=True)
            target = offset + 2 + displacement
            if begin <= target < end:
                leaders.add(target)
            if offset + 2 < end:
                leaders.add(offset + 2)
            branches.append({"offset": offset, "target": target, "kind": "jmp_rel8", "internal": begin <= target < end})
            offset += 2
            continue
        if opcode in (0x74, 0x75, 0x7C, 0x7D) and offset + 2 <= end:
            displacement = int.from_bytes(data[offset + 1:offset + 2], "little", signed=True)
            target = offset + 2 + displacement
            if begin <= target < end:
                leaders.add(target)
            if offset + 2 < end:
                leaders.add(offset + 2)
            branches.append({"offset": offset, "target": target, "kind": "conditional_branch_rel8", "internal": begin <= target < end})
            offset += 2
            continue
        offset += 1
    ordered = sorted(item for item in leaders if begin <= item < end)
    blocks = [{"begin": start, "end": (ordered[index + 1] if index + 1 < len(ordered) else end)} for index, start in enumerate(ordered)]
    return {"status": "static_cfg_only", "range": {"begin": begin, "end": end}, "leaders": ordered, "blocks": blocks, "branches": branches, "no_hook_claim": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline byte-level candidate CFG hints")
    parser.add_argument("module", type=Path)
    parser.add_argument("--begin", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = analyze_function_cfg(args.module.read_bytes(), args.begin, args.end)
    report.update({"module": str(args.module), "safety": {"read_bytes_only": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True}})
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
