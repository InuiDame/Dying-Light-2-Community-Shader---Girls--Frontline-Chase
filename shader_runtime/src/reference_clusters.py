"""Cluster static string references by nearby code offsets, read-only only."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

try:
    from .string_references import scan_module_references
except ImportError:  # direct script execution
    from string_references import scan_module_references


def cluster_references(references: Iterable[dict[str, Any]], distance: int = 128) -> dict[str, Any]:
    if distance < 0:
        raise ValueError("distance must be non-negative")
    ordered = sorted(references, key=lambda item: int(item["instruction_offset"]))
    clusters: list[list[dict[str, Any]]] = []
    for reference in ordered:
        if not clusters or int(reference["instruction_offset"]) - int(clusters[-1][-1]["instruction_offset"]) > distance:
            clusters.append([reference])
        else:
            clusters[-1].append(reference)
    result_clusters: list[dict[str, Any]] = []
    for index, cluster in enumerate(clusters):
        categories = Counter(str(item.get("category", "unknown")) for item in cluster)
        result_clusters.append({
            "cluster_id": index,
            "reference_count": len(cluster),
            "instruction_start": int(cluster[0]["instruction_offset"]),
            "instruction_end": int(cluster[-1]["instruction_offset"]),
            "category_counts": dict(sorted(categories.items())),
            "texts": [item.get("text", "") for item in cluster],
            "references": cluster,
            "evidence_level": "correlated_static_text" if len(cluster) > 1 else "single_static_text",
            "no_hook_claim": True,
        })
    return {
        "cluster_count": len(result_clusters),
        "clusters": result_clusters,
        "hook_signatures": [],
        "no_hook_claim": True,
        "safety": {
            "read_only_analysis": True,
            "no_module_load": True,
            "no_process_access": True,
            "no_memory_write": True,
        },
    }


def analyze_module(path: str | Path, min_length: int = 6, distance: int = 128) -> dict[str, Any]:
    report = scan_module_references(path, min_length)
    clustered = cluster_references(report["references"], distance)
    return {
        "module": report["module"],
        "candidate_count": report["candidate_count"],
        "reference_count": report["reference_count"],
        **clustered,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline static reference clustering")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--distance", type=int, default=128)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"mode": "offline_reference_cluster_only", "modules": [analyze_module(path, args.min_length, args.distance) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
