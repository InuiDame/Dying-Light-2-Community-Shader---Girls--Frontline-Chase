"""Read-only context windows for known static callsites.

Maps callsites to x64 RUNTIME_FUNCTION ranges and reports nearby relative
branch bytes. It does not disassemble or claim runtime semantics.
"""
from __future__ import annotations
import argparse,json,hashlib
from pathlib import Path
from typing import Any
try:
 from .pe_diagnostic import _PEReader,PEFormatError
 from .pe_function_table import parse_runtime_functions
except ImportError:
 from pe_diagnostic import _PEReader,PEFormatError
 from pe_function_table import parse_runtime_functions


def scan(path: str|Path, callsite_rvas: list[int], window: int=96)->dict[str,Any]:
 p=Path(path); data=p.read_bytes(); r=_PEReader(data); text=next((s for s in r.sections if s['name']=='.text'),None)
 if not text:return {'path':str(p),'status':'no_text','no_hook_claim':True}
 dr,ds=r.directory(3); funcs=parse_runtime_functions(data,r.rva_to_offset(dr),ds) if dr and ds else []
 out=[]; start=text['raw_offset']; end=start+text['raw_size']; base=text['virtual_address']
 for rva in callsite_rvas:
  raw=start+(rva-base); item={'callsite_rva':f'0x{rva:X}','callsite_raw_offset':raw,'target_function':None,'window':None,'nearby_relative_branches':[],'no_hook_claim':True}
  for f in funcs:
   if f['begin_rva']<=rva<f['end_rva']:
    item['target_function']={k:(f'0x{v:X}' if k!='unwind_rva' else f'0x{v:X}') for k,v in f.items()};break
  if raw<start or raw>=end:item['status']='outside_text';out.append(item);continue
  lo=max(start,raw-window);hi=min(end,raw+window); chunk=data[lo:hi]; item['window']={'start_raw':lo,'end_raw':hi,'start_rva':f'0x{base+lo-start:X}','bytes':chunk.hex(' ')}
  for i,b in enumerate(chunk):
   off=lo+i
   if b in (0xE8,0xE9) and i+5<=len(chunk):
    disp=int.from_bytes(chunk[i+1:i+5],'little',signed=True); tgt=off+5+disp; item['nearby_relative_branches'].append({'raw_offset':off,'rva':f'0x{base+off-start:X}','kind':'call_rel32' if b==0xE8 else 'jmp_rel32','target_raw':tgt,'target_rva':f'0x{base+tgt-start:X}' if start<=tgt<end else None})
   elif b==0xEB and i+2<=len(chunk):
    disp=int.from_bytes(chunk[i+1:i+2],'little',signed=True); tgt=off+2+disp; item['nearby_relative_branches'].append({'raw_offset':off,'rva':f'0x{base+off-start:X}','kind':'jmp_rel8','target_raw':tgt,'target_rva':f'0x{base+tgt-start:X}' if start<=tgt<end else None})
  out.append(item)
 return {'mode':'offline_callsite_context','path':str(p),'sha256':hashlib.sha256(data).hexdigest(),'callsite_count':len(out),'callsites':out,'no_hook_claim':True,'safety':{'read_bytes_only':True,'no_module_load':True,'no_process_access':True,'no_memory_write':True}}

def main(argv=None):
 ap=argparse.ArgumentParser();ap.add_argument('path',type=Path);ap.add_argument('--rva',action='append',required=True);ap.add_argument('--window',type=int,default=96);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args(argv);d=scan(a.path,[int(x,0) for x in a.rva],a.window);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'callsite_count':d['callsite_count'],'functions':[x['target_function'] for x in d['callsites']]},ensure_ascii=False,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
