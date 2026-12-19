import json, csv, hashlib, collections
from pathlib import Path
W=Path(__file__).resolve().parents[1]
B=W.parent/'UoC2-phase1'
P=Path(r'E:\Steam\steamapps\common\Unity of Command 2\_packages')
def read(f):return json.loads(f.read_text('utf8'))
def lines(f):return [json.loads(t) for t in f.read_text('utf8').splitlines() if t]
def dump(f,rows):f.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),'utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def base():
 manifest=read(B/'inventory/files.json')
 assert {f.relative_to(P).as_posix() for f in P.glob('*/localization/*/*') if f.is_file() and f.parent.name in ['chi','eng']}=={m['path'] for m in manifest}
 assert all(sha(P/m['path'])==m['sha256'] for m in manifest),'游戏源已变化，请先做增量扫描'
 rows=lines(B/'inventory/inventory.jsonl')
 with (B/'samples.csv').open(encoding='utf-8-sig',newline='') as f:
  samples={r[0]:r for r in list(csv.reader(f))[1:]}
 modules=collections.defaultdict(list);approved=[];allrows={}
 for i,x in enumerate(rows,1):
  key='/'.join(x['key_path']);z,=x['zh_candidates']
  r=dict(n=i,k=key,en=x['en'],zh=z['text'])
  allrows[i]=dict(**r,module=x['module'],source=x['en_file'],line=x['en_line'],chi_line=z['line'])
  if key in samples:
   s=samples[key];assert s[1:3]==[x['en'],z['text']]
   approved.append(dict(n=i,text=s[3],note=s[4],state='保留' if s[3]==z['text'] else '改译'))
  elif x['en'] is not None:modules[x['module']].append(r)
 assert len(approved)==50
 return allrows,modules,approved
if __name__=='__main__':
 rows,modules,approved=base()
 for name,rs in modules.items():dump(W/'source'/f'{name}.jsonl',rs)
 dump(W/'batches'/'A00.jsonl',approved)
 print({k:len(v) for k,v in modules.items()})
