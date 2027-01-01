"""Read-only byte fingerprints for statically mapped candidate functions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

try:
    from .call_targets import find_relative_targets
    from .candidate_cfg import analyze_function_cfg
except ImportError:
    from call_targets import find_relative_targets
    from candidate_cfg import analyze_function_cfg


def fingerprint_candidate(data: bytes, node: dict[str, Any], section: dict[str, Any] | None, window: int = 0) -> dict[str, Any]:
    function = node.get("target_function") or node.get("function") or {}
    begin_rva = function.get("begin_rva")
    end_rva = function.get("end_rva")
    if section is None or begin_rva is None or end_rva is None or int(end_rva) <= int(begin_rva):
        return {"node_id": node.get("node_id"), "target_key": node.get("target_key"), "status": "unmapped_or_invalid", "sha256": None, "byte_count": 0, "relative_targets": [], "no_hook_claim": True}
    raw_offset = int(section.get("raw_offset", 0))
    virtual_address = int(section.get("virtual_address", 0))
    begin = raw_offset + int(begin_rva) - virtual_address
    end = raw_offset + int(end_rva) - virtual_address
    if window:
        begin -= int(window)
        end += int(window)
    if begin < 0 or end > len(data) or begin >= end:
        return {"node_id": node.get("node_id"), "target_key": node.get("target_key"), "status": "unmapped_or_invalid", "sha256": None, "byte_count": 0, "relative_targets": [], "no_hook_claim": True}
    blob = data[begin:end]
    local_targets = find_relative_targets(blob, [(0, len(blob))])
    for item in local_targets:
        item["instruction_offset"] += begin
        item["target_offset"] += begin
    return {
        "node_id": node.get("node_id"),
        "target_key": node.get("target_key"),
        "status": "fingerprinted",
        "raw_range": {"begin": begin, "end": end},
        "rva_range": {"begin": int(begin_rva), "end": int(end_rva)},
        "byte_count": len(blob),
        "sha256": hashlib.sha256(blob).hexdigest(),
        "relative_targets": local_targets,
        "cfg": analyze_function_cfg(data, begin, end),
        "no_hook_claim": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline candidate function byte fingerprint")
    parser.add_argument("module", type=Path)
    parser.add_argument("--node", type=Path, required=True, help="candidate cross-check JSON")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    data = args.module.read_bytes()
    report = json.loads(args.node.read_text(encoding="utf-8"))
    candidates = []
    for module in report.get("modules", []):
        for node in module.get("candidates", []):
            section = node.get("section")
            candidates.append(fingerprint_candidate(data, node, section))
    output = {"mode": "offline_candidate_function_fingerprint_only", "module": str(args.module), "candidates": candidates, "no_hook_claim": True, "safety": {"read_bytes_only": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True}}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
