"""Read-only PE export address index.

This records export name -> ordinal -> RVA for a pinned file. Export RVAs are
inventory evidence only; this module never treats them as hook targets.
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from typing import Any
try:
    from .pe_diagnostic import PEFormatError, _PEReader, _u16, _u32
except ImportError:
    from pe_diagnostic import PEFormatError, _PEReader, _u16, _u32


def index_exports(path: str | Path, patterns: tuple[str, ...] = ()) -> dict[str, Any]:
    p = Path(path); data = p.read_bytes(); r = _PEReader(data)
    rva, size = r.directory(0)
    if not rva or not size:
        return {"path": str(p), "exports": [], "no_hook_claim": True}
    base_off = r.rva_to_offset(rva)
    base = _u32(data, base_off + 16)
    nfunc = _u32(data, base_off + 20)
    nname = _u32(data, base_off + 24)
    funcs_off = r.rva_to_offset(_u32(data, base_off + 28))
    names_off = r.rva_to_offset(_u32(data, base_off + 32))
    ords_off = r.rva_to_offset(_u32(data, base_off + 36))
    needle = tuple(x.casefold() for x in patterns)
    rows = []
    for i in range(nname):
        name_rva = _u32(data, names_off + i * 4)
        name = r._directory_c_string(name_rva)
        if needle and not any(x in name.casefold() for x in needle):
            continue
        ordinal_index = _u16(data, ords_off + i * 2)
        func_rva = _u32(data, funcs_off + ordinal_index * 4)
        forwarded = rva <= func_rva < rva + size
        rows.append({
            "name": name,
            "ordinal": base + ordinal_index,
            "rva": f"0x{func_rva:X}",
            "forwarded": forwarded,
            "no_hook_claim": True,
        })
    rows.sort(key=lambda x: (x["name"].casefold(), x["ordinal"]))
    return {
        "mode": "offline_export_address_index",
        "path": str(p),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "architecture": r.architecture_header,
        "export_directory": {"ordinal_base": base, "function_count": nfunc, "named_count": nname},
        "pattern_filter": list(patterns),
        "exports": rows,
        "no_hook_claim": True,
        "safety": {"read_bytes_only": True, "no_module_load": True, "no_process_access": True, "no_memory_write": True},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("path", type=Path, nargs="+"); ap.add_argument("--pattern", action="append", default=[]); ap.add_argument("--out", type=Path, required=True); a=ap.parse_args(argv)
    out = {"modules": [index_exports(p, tuple(a.pattern)) for p in a.path], "no_hook_claim": True}
    a.out.parent.mkdir(parents=True, exist_ok=True); a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(out, ensure_ascii=False, indent=2)); return 0

if __name__ == "__main__": raise SystemExit(main())
