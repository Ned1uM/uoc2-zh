import json,re,collections
from pathlib import Path
src={x['n']:x for x in (json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines())};seen=set();counts=collections.Counter(); mismatch=[]
for p in sorted(Path('UoC2-ZH/batches').glob('B*.jsonl')):
 for line in p.read_text(encoding='utf8').splitlines():
  r=json.loads(line);n=r['n'];assert n in src and n not in seen;seen.add(n);assert r['state'] in ('保留','改译','存疑','暂无法处理');assert r['state']!='保留' or r['text']==src[n]['zh'];assert re.findall(r'\{[^{}]*\}',r['text'])==re.findall(r'\{[^{}]*\}',src[n]['en'])
  if re.findall(r'\d+',r['text'])!=re.findall(r'\d+',src[n]['en']):mismatch.append((n,r['state'],src[n]['en'],r['text']))
  counts[r['state']]+=1
print('coverage',len(seen),'remaining',len(src)-len(seen),'states',dict(counts),'digit mismatches',len(mismatch));print('\n'.join(map(str,mismatch)))
