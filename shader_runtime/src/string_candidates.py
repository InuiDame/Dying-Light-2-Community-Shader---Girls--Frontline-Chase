"""Read-only ASCII/UTF-16 string candidate scanner for PE modules.

This is evidence collection only. It reads bytes from supplied files and never
loads a module, starts a process, scans memory, patches bytes, or emits a Hook
address/signature.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


_CATEGORY_KEYWORDS = {
    "renderer": ("render", "device", "swapchain", "swap_chain", "present", "dx11"),
    "resource": ("resource", "texture", "mesh", "buffer", "asset"),
    "material": ("material", "albedo", "roughness", "normal", "fresnel"),
    "shader": ("shader", "pipeline", "technique", "effect", "program"),
}
_CATEGORIES = ("renderer", "resource", "material", "shader", "unknown")
_PRINTABLE = re.compile(r"^[ -~]+$")


def classify_string(text: str) -> dict[str, Any]:
    normalized = text.casefold()
    for category in _CATEGORIES[:-1]:
        matched = [word for word in _CATEGORY_KEYWORDS[category] if word in normalized]
        if matched:
            return {
                "text": text,
                "category": category,
                "matched_keywords": matched,
                "no_hook_claim": True,
            }
    return {"text": text, "category": "unknown", "matched_keywords": [], "no_hook_claim": True}


def _ascii_strings(data: bytes, min_length: int) -> list[tuple[int, str, str]]:
    found: list[tuple[int, str, str]] = []
    start = None
    for index, value in enumerate(data + b"\0"):
        printable = 32 <= value <= 126
        if printable and start is None:
            start = index
        elif not printable and start is not None:
            if index - start >= min_length:
                found.append((start, data[start:index].decode("ascii"), "ascii"))
            start = None
    return found


def _utf16_strings(data: bytes, min_length: int) -> list[tuple[int, str, str]]:
    found: list[tuple[int, str, str]] = []
    index = 0
    while index + 1 < len(data):
        start = index
        chars: list[str] = []
        while index + 1 < len(data):
            code = data[index] | (data[index + 1] << 8)
            if not (32 <= code <= 126):
                break
            chars.append(chr(code))
            index += 2
        if len(chars) >= min_length:
            found.append((start, "".join(chars), "utf-16le"))
        index = max(index + 2, start + 2)
    return found


def scan_bytes(data: bytes, min_length: int = 5) -> dict[str, Any]:
    raw = _ascii_strings(data, min_length) + _utf16_strings(data, min_length)
    seen: set[tuple[int, str]] = set()
    candidates: list[dict[str, Any]] = []
    for offset, text, encoding in sorted(raw, key=lambda item: (item[0], item[2])):
        key = (offset, encoding)
        if key in seen:
            continue
        seen.add(key)
        item = classify_string(text)
        if item["category"] != "unknown":
            candidates.append({"offset": offset, "encoding": encoding, **item})
    return {
        "candidate_count": len(candidates),
        "candidates": candidates,
        "hook_signatures": [],
        "no_hook_claim": True,
    }


def scan_module_strings(path: str | Path, min_length: int = 5) -> dict[str, Any]:
    module = Path(path)
    data = module.read_bytes()
    result = scan_bytes(data, min_length)
    result.update({
        "mode": "offline_string_scan_only",
        "module": str(module),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "safety": {
            "read_bytes_only": True,
            "no_module_load": True,
            "no_process_access": True,
            "no_memory_write": True,
        },
    })
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline PE string candidate scan")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-length", type=int, default=5)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = {"modules": [scan_module_strings(path, args.min_length) for path in args.paths]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
