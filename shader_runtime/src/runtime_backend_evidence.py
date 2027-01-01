"""Read-only evidence scanner for identifying possible DL2 DX backends.

This module reads supplied text files only. It does not start the game, inspect
processes, load DLLs, query memory, or claim that a filename proves the active
renderer. Only an explicit renderer-selection log line is treated as runtime
confirmation; filename/configuration mentions remain candidate evidence.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable


_BACKEND_PATTERNS = {
    "DX11": re.compile(r"(?i)(?:runtime[_-]?dx11|rd3d11|directx\s*11|dx11)"),
    "DX12": re.compile(r"(?i)(?:runtime[_-]?dx12|rd3d12|directx\s*12|dx12)"),
}
_EXPLICIT_SELECTION = re.compile(
    r"(?i)(?:renderer|render|graphics|backend|device).{0,80}?(?:selected|active|using|initialized|initialised|backend)|first\s+present\s+drawn\s+with"
)


def scan_text(text: str, source: str = "<text>") -> dict[str, Any]:
    """Classify backend mentions without treating filenames as confirmation."""
    candidates = [name for name, pattern in _BACKEND_PATTERNS.items() if pattern.search(text)]
    explicit_match = _EXPLICIT_SELECTION.search(text)
    explicit = bool(explicit_match)
    if explicit and len(candidates) == 1:
        status = "explicit_log_evidence"
        confirmed = True
    elif candidates:
        status = "candidate_only"
        confirmed = False
    else:
        status = "no_evidence"
        confirmed = False
    return {
        "source": source,
        "backend_candidates": candidates,
        "status": status,
        "runtime_confirmed": confirmed,
        "evidence_phrases": [
            explicit_match.group(0) if explicit_match else ""
        ] + (["DirectX 11"] if re.search(r"(?i)directx\s*11", text) and explicit else [])
        + (["DirectX 12"] if re.search(r"(?i)directx\s*12", text) and explicit else []),
        "no_process_or_memory_evidence": True,
    }


def analyze_evidence(paths: Iterable[str | Path]) -> dict[str, Any]:
    """Read text evidence files and produce a fail-closed backend assessment."""
    files: list[dict[str, Any]] = []
    confirmed: set[str] = set()
    candidates: set[str] = set()
    for raw_path in paths:
        path = Path(raw_path)
        item: dict[str, Any] = {"path": str(path)}
        if not path.is_file():
            item.update({"status": "missing", "backend_candidates": [], "runtime_confirmed": False})
            files.append(item)
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            item.update({"status": "unreadable", "error": str(exc), "backend_candidates": [], "runtime_confirmed": False})
            files.append(item)
            continue
        item.update(scan_text(text, str(path)))
        candidates.update(item["backend_candidates"])
        if item["runtime_confirmed"]:
            confirmed.update(item["backend_candidates"])
        files.append(item)

    if len(confirmed) == 1:
        status = "explicit_log_evidence"
        runtime_confirmed = True
    elif len(candidates) > 1:
        status = "ambiguous"
        runtime_confirmed = False
    elif candidates:
        status = "candidate_only"
        runtime_confirmed = False
    else:
        status = "no_evidence"
        runtime_confirmed = False
    return {
        "mode": "offline_text_evidence_only",
        "status": status,
        "runtime_confirmed": runtime_confirmed,
        "candidate_backends": sorted(candidates),
        "confirmed_backends": sorted(confirmed),
        "files": files,
        "limitations": [
            "Module presence or filenames do not prove the active renderer.",
            "No process, loader log, command-line state, or runtime telemetry was queried.",
            "No hook signature or address was generated.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline DX backend evidence scanner")
    parser.add_argument("paths", nargs="+", type=Path, help="text evidence files; read-only")
    parser.add_argument("--out", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    report = analyze_evidence(args.paths)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
