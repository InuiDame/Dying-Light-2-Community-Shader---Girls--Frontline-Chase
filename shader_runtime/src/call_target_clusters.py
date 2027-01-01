"""Cluster static relative call/jump targets, read-only only."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

try:
    from .call_targets import scan_module_targets
except ImportError:  # direct script execution
    from call_targets import scan_module_targets


def _function_key(function: dict[str, Any] | None) -> str:
    if not function:
        return "unmapped"
    return f"{function.get('begin_rva')}:{function.get('end_rva')}"


def cluster_targets(targets: Iterable[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for target in targets:
        groups.setdefault(_function_key(target.get("target_function")), []).append(target)
    clusters = []
    for index, (key, items) in enumerate(sorted(groups.items())):
        directions = Counter(str(item.get("kind", "unknown")) for item in items)
        clusters.append({
            "cluster_id": index,
            "target_function": items[0].get("target_function"),
            "target_key": key,
            "reference_count": len(items),
            "direction_counts": dict(sorted(directions.items())),
            "target_offsets": [item.get("target_offset") for item in items],
            "instruction_offsets": [item.get("instruction_offset") for item in items],
            "targets": items,
            "evidence_level": "same_static_target_function" if key != "unmapped" else "unmapped_static_target",
            "no_hook_claim": True,
        })
    return {
        "cluster_count": len(clusters),
        "clusters": clusters,
        "hook_signatures": [],
        "no_hook_claim": True,
        "safety": {"read_only_analysis": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True},
    }


def analyze_module(path: str | Path, min_length: int = 6) -> dict[str, Any]:
    report = scan_module_targets(path, min_length)
    return {"module": report["module"], "target_count": report["target_count"], "relevant_target_count": report["relevant_target_count"], **cluster_targets(report["targets_near_string_references"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline call target clustering")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"mode": "offline_call_target_cluster_only", "modules": [analyze_module(path, args.min_length) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
