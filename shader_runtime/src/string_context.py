"""Read-only context index for string candidates in PE-like byte files.

The index records nearby printable text and the containing PE section when the
file parses as a PE. It never loads modules, resolves references, scans memory,
or emits a runtime address or Hook signature.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

try:
    from .pe_diagnostic import PEFormatError, _PEReader
    from .string_candidates import scan_bytes
except ImportError:  # direct script execution
    from pe_diagnostic import PEFormatError, _PEReader
    from string_candidates import scan_bytes


def _section_for_offset(sections: list[dict[str, int]], offset: int) -> str | None:
    for section in sections:
        start = section["raw_offset"]
        end = start + section["raw_size"]
        if start <= offset < end:
            return section["name"]
    return None


def _nearby_ascii(data: bytes, start: int, end: int) -> list[str]:
    raw = data[max(0, start):min(len(data), end)]
    results: list[str] = []
    current = bytearray()
    for value in raw + b"\0":
        if 32 <= value <= 126:
            current.append(value)
        elif current:
            if len(current) >= 4:
                results.append(current.decode("ascii", errors="replace"))
            current.clear()
    return results


def scan_context_bytes(
    data: bytes,
    candidates: Iterable[dict[str, Any]],
    sections: list[dict[str, int]] | None = None,
    window: int = 64,
) -> dict[str, Any]:
    if window < 0:
        raise ValueError("window must be non-negative")
    contexts: list[dict[str, Any]] = []
    for candidate in candidates:
        offset = int(candidate["offset"])
        window_start = max(0, offset - window)
        window_end = min(len(data), offset + len(str(candidate.get("text", ""))) + window)
        context = {
            "offset": offset,
            "text": candidate.get("text", ""),
            "encoding": candidate.get("encoding"),
            "category": candidate.get("category", "unknown"),
            "matched_keywords": candidate.get("matched_keywords", []),
            "section": _section_for_offset(sections or [], offset),
            "window_start": window_start,
            "window_end": window_end,
            "nearby_ascii": _nearby_ascii(data, window_start, window_end),
            "no_hook_claim": True,
        }
        contexts.append(context)
    return {
        "context_count": len(contexts),
        "contexts": contexts,
        "hook_signatures": [],
        "no_hook_claim": True,
    }


def scan_module_context(path: str | Path, min_length: int = 5, window: int = 64) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    string_report = scan_bytes(data, min_length)
    sections: list[dict[str, int]] = []
    pe_parse = "not_pe"
    try:
        reader = _PEReader(data)
        sections = reader.sections
        pe_parse = "parsed"
    except PEFormatError:
        pass
    result = scan_context_bytes(data, string_report["candidates"], sections, window)
    result.update({
        "mode": "offline_string_context_only",
        "module": str(module),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "pe_parse": pe_parse,
        "sections": sections,
        "safety": {
            "read_bytes_only": True,
            "no_module_load": True,
            "no_process_access": True,
            "no_memory_write": True,
        },
    })
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline string context index")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=5)
    parser.add_argument("--window", type=int, default=64)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_context(path, args.min_length, args.window) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
