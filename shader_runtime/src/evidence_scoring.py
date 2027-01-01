"""Explainable static evidence scoring; never a Hook decision."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from .resource_evidence_graph import build_evidence_graph
    from .call_target_clusters import analyze_module
    from .reference_windows import scan_module_windows
except ImportError:  # direct script execution
    from resource_evidence_graph import build_evidence_graph
    from call_target_clusters import analyze_module
    from reference_windows import scan_module_windows


def score_node(node: dict[str, Any]) -> dict[str, Any]:
    categories = set(node.get("keyword_categories", []))
    tags = set(node.get("evidence_tags", []))
    score = 0
    reasons: list[str] = []
    if "resource" in categories:
        score += 15
        reasons.append("resource_keyword")
    if "material" in categories:
        score += 10
        reasons.append("material_keyword")
    if "renderer" in categories:
        score += 5
        reasons.append("renderer_keyword")
    if "correlated_static_function" in tags:
        score += 15
        reasons.append("mapped_static_function")
    if "resource_creation_candidate" in tags:
        score += 35
        reasons.append("CreateShaderResourceView_text")
    if "unmapped_static_target" in tags:
        score = min(score, 30)
        reasons.append("unmapped_cap")
    score = min(score, 100)
    if "unmapped_static_target" in tags:
        grade = "unmapped_low_confidence"
    elif score >= 60:
        grade = "high_static_candidate"
    elif score >= 25:
        grade = "medium_static_candidate"
    else:
        grade = "weak_static_hint"
    return {"score": score, "grade": grade, "reasons": reasons, "no_hook_claim": True}


def score_report(report: dict[str, Any]) -> dict[str, Any]:
    modules = []
    for module in report.get("modules", []):
        nodes = []
        for node in module.get("nodes", []):
            nodes.append({**node, "priority": score_node(node)})
        modules.append({**module, "nodes": nodes})
    return {"mode": "offline_evidence_priority_only", "modules": modules, "hook_signatures": [], "no_hook_claim": True, "safety": {"read_only_analysis": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline resource evidence priority scoring")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"mode": "offline_resource_evidence_graph_only", "modules": []}
    for path in args.paths:
        clusters = analyze_module(path, args.min_length)
        windows = scan_module_windows(path, args.min_length)["windows"]
        graph = build_evidence_graph(clusters["clusters"], windows)
        report["modules"].append({"module": str(path), **graph})
    scored = score_report(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(scored, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(scored, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
