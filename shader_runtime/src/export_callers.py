"""Offline exact relative CALL/JMP caller index for exported RVAs.

This is a byte-level index only. It does not disassemble, infer semantics, or
produce hook targets.
"""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from typing import Any
try:
    from .pe_diagnostic import _PEReader, PEFormatError, _u16, _u32
except ImportError:
    from pe_diagnostic import _PEReader, PEFormatError, _u16, _u32


def export_rows(data: bytes, reader: _PEReader, patterns: tuple[str, ...]):
    rva,size=reader.directory(0)
    if not rva or not size:return []
    o=reader.rva_to_offset(rva); base=_u32(data,o+16); nf=_u32(data,o+20); nn=_u32(data,o+24)
    fo=reader.rva_to_offset(_u32(data,o+28)); no=reader.rva_to_offset(_u32(data,o+32)); oo=reader.rva_to_offset(_u32(data,o+36))
    needle=tuple(x.casefold() for x in patterns); rows=[]
    for i in range(nn):
        name=reader._directory_c_string(_u32(data,no+i*4))
        if needle and not any(k in name.casefold() for k in needle):continue
        oi=_u16(data,oo+i*2); frva=_u32(data,fo+oi*4)
        try:
            raw_offset = reader.rva_to_offset(frva)
        except PEFormatError:
            raw_offset = None
        rows.append({'name':name,'ordinal':base+oi,'rva':frva,'raw_offset':raw_offset})
    return rows


def scan(path: str|Path, patterns: tuple[str,...]) -> dict[str,Any]:
    p=Path(path); data=p.read_bytes(); r=_PEReader(data)
    text=next((s for s in r.sections if s['name']=='.text'),None)
    if not text:return {'path':str(p),'status':'no_text','no_hook_claim':True}
    start,end=text['raw_offset'],text['raw_offset']+text['raw_size']; ex=export_rows(data,r,patterns)
    by_raw={x['raw_offset']:x for x in ex if x['raw_offset'] is not None}; calls=[]
    for off in range(start,end-4):
        op=data[off]
        if op not in (0xE8,0xE9):continue
        target=off+5+int.from_bytes(data[off+1:off+5],'little',signed=True)
        if target in by_raw:
            x=by_raw[target]; calls.append({'caller_raw_offset':off,'caller_rva':text['virtual_address']+off-start,'kind':'call_rel32' if op==0xE8 else 'jmp_rel32','target_export':x['name'],'target_rva':f"0x{x['rva']:X}",'bytes':data[off:off+5].hex(' '),'no_hook_claim':True})
    return {'mode':'offline_exact_export_callers','path':str(p),'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'pattern_filter':list(patterns),'export_count':len(ex),'exports':[{**x,'rva':f"0x{x['rva']:X}"} for x in ex],'exact_relative_callers':calls,'caller_count':len(calls),'no_hook_claim':True,'safety':{'read_bytes_only':True,'no_module_load':True,'no_process_access':True,'no_memory_write':True}}


def main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('path',type=Path,nargs='+');ap.add_argument('--pattern',action='append',default=[]);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args(argv)
    d={'modules':[scan(p,tuple(a.pattern)) for p in a.path],'no_hook_claim':True};a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'modules':[{'path':x['path'],'caller_count':x.get('caller_count')} for x in d['modules']]},ensure_ascii=False,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
