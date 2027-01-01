"""Read-only targeted RIP-relative references for named strings."""
from __future__ import annotations
import argparse,json,hashlib,re
from pathlib import Path
try:
 from .pe_diagnostic import _PEReader,PEFormatError
except ImportError:
 from pe_diagnostic import _PEReader,PEFormatError

def strings(data,min_len=5):
 out=[]; i=0
 while i<len(data):
  if 32<=data[i]<=126:
   s=i
   while i<len(data) and 32<=data[i]<=126:i+=1
   if i-s>=min_len:out.append((s,data[s:i].decode('ascii','replace'),'ascii'))
  else:i+=1
 i=0
 while i+1<len(data):
  s=i; c=[]
  while i+1<len(data):
   x=data[i]|data[i+1]<<8
   if not 32<=x<=126:break
   c.append(chr(x));i+=2
  if len(c)>=min_len:out.append((s,''.join(c),'utf-16le'))
  i=max(i+2,s+2)
 return out

def scan(path,terms):
 p=Path(path); data=p.read_bytes(); r=_PEReader(data); text=next((x for x in r.sections if x['name'] in ('.text','CODE')),None); ranges=[] if not text else [(text['raw_offset'],text['raw_offset']+text['raw_size'])]
 ss=[x for x in strings(data) if any(t.casefold() in x[1].casefold() for t in terms)]; targets={o:(t,e) for o,t,e in ss}; refs=[]
 for off in range(max(0,len(data)-7)):
  if not any(a<=off<b for a,b in ranges):continue
  kind=None
  if data[off:off+3] in (b'\x48\x8d\x0d',b'\x48\x8b\x0d'):kind='lea_rip_relative' if data[off+1]==0x8d else 'mov_rip_relative'
  if not kind:continue
  tgt=off+7+int.from_bytes(data[off+3:off+7],'little',signed=True)
  if tgt in targets:refs.append({'instruction_raw_offset':off,'instruction_rva':f'0x{(text["virtual_address"]+off-text["raw_offset"]):X}','target_raw_offset':tgt,'kind':kind,'text':targets[tgt][0],'encoding':targets[tgt][1],'bytes':data[off:off+7].hex(' '),'no_hook_claim':True})
 return {'mode':'offline_targeted_string_refs','path':str(p),'sha256':hashlib.sha256(data).hexdigest(),'terms':list(terms),'target_strings':[{'offset':o,'text':t,'encoding':e} for o,t,e in ss],'reference_count':len(refs),'references':refs,'no_hook_claim':True,'safety':{'read_bytes_only':True,'no_module_load':True,'no_process_access':True,'no_memory_write':True}}
def main(argv=None):
 ap=argparse.ArgumentParser();ap.add_argument('path',type=Path);ap.add_argument('--term',action='append',required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args(argv);d=scan(a.path,a.term);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'target_strings':len(d['target_strings']),'reference_count':d['reference_count']},ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
