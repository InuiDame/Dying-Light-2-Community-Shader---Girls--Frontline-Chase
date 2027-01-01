"""Read-only PE (EXE/DLL) diagnostics using only the Python standard library.

The module reads bytes from a file and never opens a process, loads a DLL,
injects code, writes the inspected file, or deploys anything.  It extracts the
basic DOS/PE headers, architecture, version resource (when present), imported
DLL names, exported symbol names, file size, and SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path
from typing import Any


class PEFormatError(ValueError):
    """Raised when an input does not contain a safely parseable PE image."""


_MACHINE_NAMES = {
    0x014C: ("I386", "x86"),
    0x0200: ("IA64", "IA64"),
    0x01C0: ("ARM", "ARM"),
    0x01C4: ("ARMNT", "ARM"),
    0xAA64: ("ARM64", "ARM64"),
    0x8664: ("AMD64", "x64"),
}

# These are deliberately textual hints only.  An exported symbol is never
# treated as a Hook target by this module; the explicit claim travels with
# every candidate so consumers cannot mistake this report for Hook evidence.
_EXPORT_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "renderer": ("renderer", "render", "swapchain", "swap_chain", "device"),
    "resource": ("resource", "texture", "mesh", "buffer", "stream", "asset"),
    "material": ("material", "mat"),
    "shader": ("shader", "technique", "pipeline", "program", "effect"),
}
_EXPORT_CATEGORIES = ("renderer", "resource", "material", "shader", "unknown")


def classify_export_symbol(name: str) -> tuple[str, list[str]]:
    """Classify an export by case-insensitive keyword hints.

    This is an offline naming heuristic, not semantic analysis.  The first
    category in the documented order wins when a name contains multiple
    category keywords.  Unknown names are retained rather than discarded.
    """
    if not isinstance(name, str):
        raise TypeError("export name must be a string")
    normalized = name.casefold()
    for category in _EXPORT_CATEGORIES[:-1]:
        matched = [keyword for keyword in _EXPORT_CATEGORY_KEYWORDS[category]
                   if keyword in normalized]
        if matched:
            return category, matched
    return "unknown", []


def filter_export_candidates(exports: list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
    """Return read-only export candidates grouped by naming category.

    ``no_hook_claim`` is always true: exports are candidate labels only and
    do not establish an address, call site, signature, or calling convention.
    """
    candidates: list[dict[str, Any]] = []
    for name in exports:
        category, matched_keywords = classify_export_symbol(name)
        candidates.append({
            "name": name,
            "category": category,
            "matched_keywords": matched_keywords,
            "no_hook_claim": True,
        })
    return candidates


def _u16(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 2 > len(data):
        raise PEFormatError(f"truncated uint16 at offset 0x{offset:x}")
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise PEFormatError(f"truncated uint32 at offset 0x{offset:x}")
    return struct.unpack_from("<I", data, offset)[0]


def _u64(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(data):
        raise PEFormatError(f"truncated uint64 at offset 0x{offset:x}")
    return struct.unpack_from("<Q", data, offset)[0]


def _read_c_string(data: bytes, offset: int, limit: int | None = None) -> str:
    if offset < 0 or offset >= len(data):
        raise PEFormatError(f"string offset outside file: 0x{offset:x}")
    end_limit = len(data) if limit is None else min(limit, len(data))
    end = data.find(b"\0", offset, end_limit)
    if end < 0:
        raise PEFormatError(f"unterminated string at offset 0x{offset:x}")
    return data[offset:end].decode("ascii", errors="replace")


def _align(value: int, alignment: int = 4) -> int:
    return (value + alignment - 1) & ~(alignment - 1)


def _version_tuple(value: int) -> str:
    return ".".join(str((value >> shift) & 0xFFFF) for shift in (48, 32, 16, 0))


class _PEReader:
    def __init__(self, data: bytes):
        self.data = data
        if len(data) < 0x40 or data[:2] != b"MZ":
            raise PEFormatError("missing DOS MZ signature")
        self.e_lfanew = _u32(data, 0x3C)
        if self.e_lfanew + 24 > len(data) or data[self.e_lfanew:self.e_lfanew + 4] != b"PE\0\0":
            raise PEFormatError("missing PE signature")
        self.coff = self.e_lfanew + 4
        self.machine = _u16(data, self.coff)
        self.section_count = _u16(data, self.coff + 2)
        self.timestamp = _u32(data, self.coff + 4)
        self.optional_size = _u16(data, self.coff + 16)
        self.optional = self.coff + 20
        if self.optional + self.optional_size > len(data) or self.optional_size < 2:
            raise PEFormatError("truncated optional header")
        self.magic = _u16(data, self.optional)
        if self.magic == 0x10B:
            self.architecture_header = "PE32"
            self.image_base = _u32(data, self.optional + 28)
            self.number_rva_offset = self.optional + 92
            self.directory_offset = self.optional + 96
        elif self.magic == 0x20B:
            self.architecture_header = "PE32+"
            self.image_base = _u64(data, self.optional + 24)
            self.number_rva_offset = self.optional + 108
            self.directory_offset = self.optional + 112
        else:
            raise PEFormatError(f"unsupported optional header magic 0x{self.magic:04x}")
        if self.number_rva_offset + 4 > self.optional + self.optional_size:
            raise PEFormatError("optional header has no data-directory count")
        self.directory_count = min(_u32(data, self.number_rva_offset), 16)
        directory_bytes = self.directory_count * 8
        if self.directory_offset + directory_bytes > self.optional + self.optional_size:
            raise PEFormatError("truncated data directories")
        self.sections = self._read_sections()

    def _read_sections(self) -> list[dict[str, int]]:
        start = self.optional + self.optional_size
        end = start + self.section_count * 40
        if end > len(self.data):
            raise PEFormatError("truncated section table")
        sections: list[dict[str, int]] = []
        for index in range(self.section_count):
            offset = start + index * 40
            raw_name = self.data[offset:offset + 8].split(b"\0", 1)[0]
            sections.append({
                "name": raw_name.decode("ascii", errors="replace"),
                "virtual_size": _u32(self.data, offset + 8),
                "virtual_address": _u32(self.data, offset + 12),
                "raw_size": _u32(self.data, offset + 16),
                "raw_offset": _u32(self.data, offset + 20),
            })
        return sections

    def directory(self, index: int) -> tuple[int, int]:
        if index >= self.directory_count:
            return 0, 0
        offset = self.directory_offset + index * 8
        return _u32(self.data, offset), _u32(self.data, offset + 4)

    def rva_to_offset(self, rva: int, allow_header: bool = True) -> int:
        if allow_header and rva < self.sections[0]["raw_offset"] if self.sections else allow_header:
            if rva < len(self.data):
                return rva
        for section in self.sections:
            start = section["virtual_address"]
            span = max(section["virtual_size"], section["raw_size"])
            if start <= rva < start + span:
                relative = rva - start
                if relative >= section["raw_size"]:
                    raise PEFormatError(f"RVA 0x{rva:x} points beyond raw section data")
                result = section["raw_offset"] + relative
                if result >= len(self.data):
                    raise PEFormatError(f"RVA 0x{rva:x} maps outside file")
                return result
        raise PEFormatError(f"RVA 0x{rva:x} does not map to a section")

    def _directory_c_string(self, rva: int) -> str:
        return _read_c_string(self.data, self.rva_to_offset(rva))

    def imports(self) -> list[str]:
        rva, size = self.directory(1)
        if not rva or not size:
            return []
        offset = self.rva_to_offset(rva)
        names: list[str] = []
        max_count = max(1, size // 20 + 1)
        for index in range(max_count):
            item = offset + index * 20
            if item + 20 > len(self.data):
                raise PEFormatError("truncated import descriptor table")
            original_first_thunk = _u32(self.data, item)
            name_rva = _u32(self.data, item + 12)
            first_thunk = _u32(self.data, item + 16)
            if not (original_first_thunk or name_rva or first_thunk):
                break
            if not name_rva:
                raise PEFormatError("import descriptor has no DLL name")
            names.append(self._directory_c_string(name_rva))
        return names

    def exports(self) -> list[str]:
        rva, size = self.directory(0)
        if not rva or not size:
            return []
        offset = self.rva_to_offset(rva)
        if offset + 40 > len(self.data):
            raise PEFormatError("truncated export directory")
        number_of_names = _u32(self.data, offset + 24)
        names_rva = _u32(self.data, offset + 32)
        if number_of_names == 0:
            return []
        names_offset = self.rva_to_offset(names_rva)
        if number_of_names > (len(self.data) - names_offset) // 4:
            raise PEFormatError("truncated export name pointer table")
        names = []
        for index in range(number_of_names):
            name_rva = _u32(self.data, names_offset + index * 4)
            names.append(self._directory_c_string(name_rva))
        return names

    def _resource_string(self, resource_base: int, relative: int) -> str:
        offset = resource_base + relative
        length = _u16(self.data, offset)
        raw_start = offset + 2
        raw_end = raw_start + length * 2
        if raw_end > len(self.data):
            raise PEFormatError("truncated resource directory string")
        return self.data[raw_start:raw_end].decode("utf-16le", errors="replace")

    def _resource_entries(self, offset: int) -> list[tuple[int | str, int, bool]]:
        if offset + 16 > len(self.data):
            raise PEFormatError("truncated resource directory")
        named = _u16(self.data, offset + 12)
        identified = _u16(self.data, offset + 14)
        total = named + identified
        base = self._resource_base
        entries = []
        for index in range(total):
            item = offset + 16 + index * 8
            if item + 8 > len(self.data):
                raise PEFormatError("truncated resource directory entry")
            name_or_id = _u32(self.data, item)
            if name_or_id & 0x80000000:
                key: int | str = self._resource_string(base, name_or_id & 0x7FFFFFFF)
            else:
                key = name_or_id
            child = _u32(self.data, item + 4)
            entries.append((key, child & 0x7FFFFFFF, bool(child & 0x80000000)))
        return entries

    def _find_version_data(self, directory_offset: int) -> tuple[int, int] | None:
        type_entry = next((entry for entry in self._resource_entries(directory_offset) if entry[0] == 16), None)
        if type_entry is None or not type_entry[2]:
            return None
        name_entry = self._resource_entries(self._resource_base + type_entry[1] + 0)
        if not name_entry:
            return None
        first_name = name_entry[0]
        if not first_name[2]:
            return None
        lang_entries = self._resource_entries(self._resource_base + first_name[1])
        if not lang_entries or lang_entries[0][2]:
            return None
        data_entry_offset = self._resource_base + lang_entries[0][1]
        if data_entry_offset + 16 > len(self.data):
            raise PEFormatError("truncated version resource data entry")
        data_rva = _u32(self.data, data_entry_offset)
        data_size = _u32(self.data, data_entry_offset + 4)
        data_offset = self.rva_to_offset(data_rva)
        if data_offset + data_size > len(self.data):
            raise PEFormatError("truncated version resource payload")
        return data_offset, data_size

    def version_info(self) -> dict[str, Any] | None:
        rva, size = self.directory(2)
        if not rva or not size:
            return None
        self._resource_base = self.rva_to_offset(rva)
        payload = self._find_version_data(self._resource_base)
        if payload is None:
            return None
        offset, length = payload
        end = offset + length
        if offset + 6 > end:
            raise PEFormatError("truncated VS_VERSION_INFO")

        strings: dict[str, str] = {}
        fixed: dict[str, str] = {}

        def parse_block(position: int, block_end: int, parent_key: str = "") -> int:
            if position + 6 > block_end:
                return block_end
            block_start = position
            block_length = _u16(self.data, position)
            value_length = _u16(self.data, position + 2)
            value_type = _u16(self.data, position + 4)
            if block_length < 6 or block_start + block_length > block_end:
                return block_end
            key_pos = position + 6
            key_chars: list[int] = []
            while key_pos + 2 <= block_start + block_length:
                char = _u16(self.data, key_pos)
                key_pos += 2
                if char == 0:
                    break
                key_chars.append(char)
            key = "".join(chr(char) for char in key_chars)
            value_pos = _align(key_pos)
            # VS_VERSION_INFO uses byte counts for binary values and UTF-16
            # code-unit counts for string values.
            value_bytes = value_length if value_type == 0 else value_length * 2
            value_end = min(value_pos + value_bytes, block_start + block_length)
            if key == "VS_VERSION_INFO" and value_bytes >= 52 and value_pos + 52 <= block_start + block_length:
                values = struct.unpack_from("<13I", self.data, value_pos)
                fixed["file_version"] = _version_tuple((values[2] << 32) | values[3])
                fixed["product_version"] = _version_tuple((values[4] << 32) | values[5])
            elif value_type == 1 and value_length and value_pos + value_bytes <= block_start + block_length:
                raw = self.data[value_pos:value_end]
                text = raw.decode("utf-16le", errors="replace").rstrip("\0")
                if key and key not in ("StringFileInfo", "VarFileInfo"):
                    strings[key] = text
            child_pos = _align(value_end)
            while child_pos + 6 <= block_start + block_length:
                next_pos = parse_block(child_pos, block_start + block_length, key)
                if next_pos <= child_pos:
                    break
                child_pos = _align(next_pos)
            return block_start + block_length

        parse_block(offset, end)
        if not fixed and not strings:
            return None
        result: dict[str, Any] = {"fixed": fixed, "strings": dict(sorted(strings.items()))}
        return result

    def report(self, path: Path) -> dict[str, Any]:
        machine_name, architecture = _MACHINE_NAMES.get(self.machine, (f"UNKNOWN_0x{self.machine:04X}", "unknown"))
        exports = self.exports()
        report: dict[str, Any] = {
            "path": str(path),
            "size": len(self.data),
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "dos": {"signature": "MZ", "e_lfanew": self.e_lfanew},
            "pe": {
                "signature": "PE\\0\\0",
                "machine": {"code": f"0x{self.machine:04X}", "name": machine_name},
                "architecture": architecture,
                "optional_header": self.architecture_header,
                "image_base": self.image_base,
                "number_of_sections": self.section_count,
                "timestamp": self.timestamp,
            },
            "sections": [dict(section) for section in self.sections],
            "version": self.version_info(),
            "imports": self.imports(),
            "exports": exports,
            "export_candidates": filter_export_candidates(exports),
        }
        return report


def inspect_pe(path: str | Path) -> dict[str, Any]:
    """Read and diagnose one EXE/DLL without loading it as executable code."""
    file_path = Path(path)
    data = file_path.read_bytes()
    return _PEReader(data).report(file_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only DOS/PE diagnostic for an EXE or DLL")
    parser.add_argument("path", type=Path, help="local EXE/DLL path; it is read as bytes only")
    args = parser.parse_args(argv)
    try:
        report = inspect_pe(args.path)
    except (OSError, PEFormatError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
