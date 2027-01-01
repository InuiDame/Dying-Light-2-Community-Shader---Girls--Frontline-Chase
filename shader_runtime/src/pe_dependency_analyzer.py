"""Offline dependency analysis for a supplied set of PE modules.

Only the supplied EXE/DLL files are read as bytes through :func:`inspect_pe`.
This module never starts a process, loads a DLL, searches for or modifies a
module, or performs runtime dependency resolution.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

try:  # Supports both ``python -m src...`` and direct script execution.
    from .pe_diagnostic import PEFormatError, filter_export_candidates, inspect_pe
except ImportError:  # pragma: no cover - direct CLI fallback
    from pe_diagnostic import PEFormatError, filter_export_candidates, inspect_pe


def _module_name(path: str | Path) -> str:
    """Return a case-insensitive comparison key for a module basename."""
    # PE import names use Windows separators even when an input path is being
    # handled on another platform.  Keep matching limited to the basename.
    raw = str(path).replace("\\", "/")
    return raw.rsplit("/", 1)[-1].casefold()


def _architecture(report: dict[str, Any]) -> str:
    pe = report.get("pe", {})
    return str(pe.get("architecture", "unknown"))


def _architecture_status(left: str, right: str) -> str:
    if left == "unknown" or right == "unknown":
        return "unknown"
    return "consistent" if left == right else "mismatch"


def analyze_dependencies(paths: Iterable[str | Path]) -> dict[str, Any]:
    """Analyze imports and local dependency edges for ``paths``.

    ``paths`` is the complete local module set used for name matching.  An
    imported DLL that is not in this set is reported as a *candidate* rather
    than being treated as proven missing from the operating system: this is an
    offline, input-bounded analysis and does not search or load anything.
    """
    input_paths = [Path(path) for path in paths]
    if not input_paths:
        raise ValueError("at least one EXE or DLL path is required")

    reports: list[dict[str, Any]] = []
    for path in input_paths:
        report = inspect_pe(path)
        reports.append(report)

    # Keep duplicate basenames visible in the report.  A name with more than
    # one local target is ambiguous, so it is not silently turned into one edge.
    local_by_name: dict[str, list[int]] = {}
    for index, path in enumerate(input_paths):
        local_by_name.setdefault(_module_name(path), []).append(index)

    modules: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    missing_candidates: list[dict[str, Any]] = []
    for source_index, (path, report) in enumerate(zip(input_paths, reports)):
        source_name = path.name
        source_arch = _architecture(report)
        imports = list(report.get("imports", []))
        local_imports: list[str] = []
        missing_imports: list[str] = []
        for imported in imports:
            targets = local_by_name.get(_module_name(imported), [])
            if not targets:
                missing_imports.append(imported)
                missing_candidates.append({
                    "module": source_name,
                    "module_path": str(path),
                    "name": imported,
                    "candidate_names": [imported],
                    "reason": "not present in supplied module set",
                })
                continue
            local_imports.append(imported)
            if len(targets) > 1:
                edges.append({
                    "source": source_name,
                    "source_path": str(path),
                    "import": imported,
                    "targets": [str(input_paths[index]) for index in targets],
                    "ambiguous": True,
                    "architecture": "unknown",
                })
                continue
            target_index = targets[0]
            target_path = input_paths[target_index]
            target_arch = _architecture(reports[target_index])
            status = _architecture_status(source_arch, target_arch)
            edges.append({
                "source": source_name,
                "source_path": str(path),
                "import": imported,
                "target": target_path.name,
                "target_path": str(target_path),
                "ambiguous": False,
                "architecture": status,
            })

        exports = list(report.get("exports", []))
        modules.append({
            "path": str(path),
            "name": source_name,
            "architecture": source_arch,
            "imports": imports,
            "local_imports": local_imports,
            "missing_dependencies": missing_imports,
            "exports": exports,
            "export_candidates": filter_export_candidates(exports),
        })

    architectures = sorted({
        module["architecture"] for module in modules
        if module["architecture"] != "unknown"
    })
    mismatches = [edge for edge in edges if edge.get("architecture") == "mismatch"]
    if len(architectures) > 1:
        for module in modules:
            if module["architecture"] == "unknown":
                continue
            for other in architectures:
                if other != module["architecture"]:
                    mismatches.append({
                        "kind": "input_set_mismatch",
                        "module": module["name"],
                        "architecture": module["architecture"],
                        "other_architecture": other,
                    })
                    break
    if mismatches:
        consistency_status = "inconsistent"
    elif not architectures:
        consistency_status = "unknown"
    else:
        consistency_status = "consistent"

    unique_missing = sorted({item["name"] for item in missing_candidates}, key=str.casefold)
    return {
        "modules": modules,
        "dependency_edges": edges,
        "missing_dependencies": unique_missing,
        "missing_dependency_candidates": missing_candidates,
        "architecture_consistency": {
            "status": consistency_status,
            "consistent": consistency_status == "consistent",
            "architectures": architectures,
            "mismatches": mismatches,
        },
        "summary": {
            "module_count": len(modules),
            "dependency_edge_count": len(edges),
            "missing_dependency_count": len(unique_missing),
        },
    }


# Descriptive aliases for callers that prefer an explicit PE-oriented name.
analyze_module_dependencies = analyze_dependencies
analyze_pe_dependencies = analyze_dependencies


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline, read-only import dependency analysis for EXE/DLL files"
    )
    parser.add_argument(
        "paths", nargs="+", type=Path,
        help="local EXE/DLL paths; all files are read as bytes only",
    )
    args = parser.parse_args(argv)
    try:
        result = analyze_dependencies(args.paths)
    except (OSError, PEFormatError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
