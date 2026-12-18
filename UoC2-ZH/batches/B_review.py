import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[123456].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
c=collections.Counter(re.sub(r'\d+','#',x['en']) for x in A if x['n'] not in done)
for p,n in list(c.most_common())[100:230]:
 print(n,p,'|',next(x['zh'] for x in A if x['n'] not in done and re.sub(r'\d+','#',x['en'])==p))
