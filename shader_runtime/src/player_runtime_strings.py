"""Read-only targeted ASCII/UTF-16 string index for player assembly clues."""
from __future__ import annotations
import argparse,hashlib,json,re
from pathlib import Path
KEYWORDS=('player','playerstate','inventory','equipment','outfit','wardrobe','appearance','model','mesh','skeleton','slot','armor','character','entity','body')
PAT=re.compile('|'.join(re.escape(x) for x in KEYWORDS),re.I)
def scan(path,min_len=5,context=48):
 p=Path(path); data=p.read_bytes(); found=[]
 def add(off,text,enc):
  if PAT.search(text): found.append({'offset':off,'encoding':enc,'text':text,'context':data[max(0,off-context):min(len(data),off+len(text.encode('utf-16le' if enc=='utf-16le' else 'ascii'))+context)].hex(' '),'no_hook_claim':True})
 i=0
 while i<len(data):
  if 32<=data[i]<=126:
   s=i
   while i<len(data) and 32<=data[i]<=126:i+=1
   if i-s>=min_len:add(s,data[s:i].decode('ascii','replace'),'ascii')
  else:i+=1
 i=0
 while i+1<len(data):
  s=i; chars=[]
  while i+1<len(data):
   c=data[i]|(data[i+1]<<8)
   if not 32<=c<=126:break
   chars.append(chr(c));i+=2
  if len(chars)>=min_len:add(s,''.join(chars),'utf-16le')
  i=max(i+2,s+2)
 return {'mode':'offline_targeted_player_strings','path':str(p),'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'match_count':len(found),'matches':found,'no_hook_claim':True,'safety':{'read_bytes_only':True,'no_module_load':True,'no_process_access':True,'no_memory_write':True}}
def main(argv=None):
 ap=argparse.ArgumentParser();ap.add_argument('paths',nargs='+',type=Path);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args(argv);d={'modules':[scan(x) for x in a.paths],'no_hook_claim':True};a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'modules':[{'path':x['path'],'match_count':x['match_count']} for x in d['modules']]},ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
