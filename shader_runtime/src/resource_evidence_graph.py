"""Build a conservative static resource-path evidence graph."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

try:
    from .call_target_clusters import analyze_module as analyze_cluster_module
    from .reference_windows import scan_module_windows
except ImportError:  # direct script execution
    from call_target_clusters import analyze_module as analyze_cluster_module
    from reference_windows import scan_module_windows


def build_evidence_graph(clusters: Iterable[dict[str, Any]], windows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    windows = list(windows)
    nodes: list[dict[str, Any]] = []
    for index, cluster in enumerate(clusters):
        categories = {str(item.get("category", "unknown")) for item in cluster.get("targets", [])}
        nearby = list(windows)
        categories.update(str(item.get("category", "unknown")) for item in nearby)
        keyword_categories = sorted(categories - {"unknown"})
        if cluster.get("evidence_level") == "unmapped_static_target":
            tags = ["unmapped_static_target"]
        else:
            tags = ["correlated_static_function"]
            if "resource" in keyword_categories and any("CreateShaderResourceView" in str(item.get("text", "")) for item in cluster.get("targets", [])):
                tags.append("resource_creation_candidate")
            if "material" in keyword_categories:
                tags.append("material_keyword_nearby")
        nodes.append({
            "node_id": index,
            "target_key": cluster.get("target_key"),
            "target_function": cluster.get("target_function"),
            "keyword_categories": keyword_categories,
            "evidence_tags": tags,
            "target_count": cluster.get("reference_count", 0),
            "texts": [item.get("text", "") for item in cluster.get("targets", [])],
            "no_hook_claim": True,
        })
    return {"node_count": len(nodes), "nodes": nodes, "hook_signatures": [], "no_hook_claim": True, "safety": {"read_only_analysis": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline resource evidence graph")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"mode": "offline_resource_evidence_graph_only", "modules": []}
    for path in args.paths:
        clusters = analyze_cluster_module(path, args.min_length)
        windows = scan_module_windows(path, args.min_length)["windows"]
        graph = build_evidence_graph(clusters["clusters"], windows)
        report["modules"].append({"module": str(path), **graph})
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
