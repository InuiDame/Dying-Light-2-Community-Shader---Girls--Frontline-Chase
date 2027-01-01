"""Conservative offline cross-check for scored renderer/resource candidates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from .pe_diagnostic import inspect_pe
    from .resource_evidence_graph import build_evidence_graph
    from .evidence_scoring import score_report
    from .call_target_clusters import analyze_module
    from .reference_windows import scan_module_windows
except ImportError:
    from pe_diagnostic import inspect_pe
    from resource_evidence_graph import build_evidence_graph
    from evidence_scoring import score_report
    from call_target_clusters import analyze_module
    from reference_windows import scan_module_windows


def _section_for_rva(sections: list[dict[str, Any]], rva: int) -> dict[str, Any] | None:
    for section in sections:
        start = int(section.get("virtual_address", 0))
        span = max(int(section.get("virtual_size", 0)), int(section.get("raw_size", 0)))
        if start <= rva < start + span:
            return section
    return None


def _rva_to_raw(section: dict[str, Any] | None, rva: int) -> int | None:
    if section is None:
        return None
    relative = rva - int(section.get("virtual_address", 0))
    if relative < 0 or relative >= int(section.get("raw_size", 0)):
        return None
    return int(section.get("raw_offset", 0)) + relative


def crosscheck_node(module: dict[str, Any], node: dict[str, Any], windows: list[dict[str, Any]]) -> dict[str, Any]:
    """Cross-check one scored node without treating it as a runtime target."""
    function = node.get("target_function") or {}
    begin_rva = function.get("begin_rva")
    end_rva = function.get("end_rva")
    sections = module.get("sections", [])
    section = _section_for_rva(sections, int(begin_rva)) if begin_rva is not None else None
    local_texts: list[str] = []
    if begin_rva is not None and end_rva is not None and section is not None:
        begin_raw = _rva_to_raw(section, int(begin_rva))
        end_raw = _rva_to_raw(section, int(end_rva))
        if begin_raw is not None and end_raw is not None:
            for item in windows:
                offset = item.get("instruction_offset")
                text = str(item.get("text", ""))
                if offset is not None and begin_raw <= int(offset) < end_raw and text:
                    local_texts.append(text)
    imports = [str(item) for item in module.get("imports", [])]
    d3d11_related = sorted({item for item in imports if any(token in item.casefold() for token in ("d3d11", "dxgi", "dxil", "shader"))})
    resource_api_texts = sorted({text for text in local_texts if any(token in text.casefold() for token in ("createshaderresourceview", "createtexture", "createbuffer", "resourceview"))})
    conclusion = "static_evidence_insufficient_for_runtime_claim"
    if section is not None and (d3d11_related or resource_api_texts):
        conclusion = "static_cross_evidence_warrants_manual_disassembly"
    return {
        "node_id": node.get("node_id"),
        "target_key": node.get("target_key"),
        "priority": node.get("priority", {}),
        "module_sha256": module.get("sha256"),
        "module_size": module.get("size"),
        "architecture": module.get("pe", {}).get("architecture"),
        "file_version": (module.get("version") or {}).get("fixed", {}).get("file_version"),
        "section": section,
        "function": {"begin_rva": begin_rva, "end_rva": end_rva, "unwind_rva": function.get("unwind_rva")},
        "imports": {"d3d11_related": d3d11_related, "count": len(imports)},
        "resource_api_texts": resource_api_texts,
        "nearby_texts": sorted(set(local_texts)),
        "conclusion": conclusion,
        "no_hook_claim": True,
    }


def crosscheck_module(path: str | Path, min_length: int = 6) -> dict[str, Any]:
    module_path = Path(path)
    module = inspect_pe(module_path)
    # inspect_pe exposes section metadata; no module is loaded.
    return _crosscheck_module_from_reports(module_path, module, min_length)


def _crosscheck_module_from_reports(path: Path, module: dict[str, Any], min_length: int) -> dict[str, Any]:
    # Sections are added by inspect_pe in current builds; retain graceful fallback.
    clusters = analyze_module(path, min_length)
    windows = scan_module_windows(path, min_length)["windows"]
    graph = build_evidence_graph(clusters["clusters"], windows)
    scored_nodes = score_report({"modules": [{"module": str(path), **graph}]} )["modules"][0]["nodes"]
    nodes = []
    for node in scored_nodes:
        nodes.append(crosscheck_node(module, node, windows))
    return {"module": str(path), "candidates": nodes, "no_hook_claim": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline cross-check of static renderer/resource candidates")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {
        "mode": "offline_candidate_crosscheck_only",
        "modules": [crosscheck_module(path, args.min_length) for path in args.paths],
        "no_hook_claim": True,
        "safety": {"read_only_analysis": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True},
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
