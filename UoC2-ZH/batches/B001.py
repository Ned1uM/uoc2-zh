import json,re,collections
from pathlib import Path
source=Path('UoC2-ZH/source/units.jsonl'); out=Path('UoC2-ZH/batches/B001.jsonl')
A=[json.loads(l) for l in source.read_text(encoding='utf8').splitlines()]
rules={'RD':('第{}步兵师','RD：步兵师'), 'ID':('第{}步兵师','ID：步兵师'), 'Rifle Corps':('第{}步兵军','Rifle Corps：步兵军'), 'Regiment':('第{}团','Regiment：团'), 'RC':('第{}步兵军','RC：步兵军'), 'GRD':('近卫第{}步兵师','GRD：近卫步兵师'), 'Rifle Bde.':('第{}步兵旅','Rifle Bde.：步兵旅'), 'US ID':('美国第{}步兵师','US ID：美国步兵师'), 'Guards RD':('近卫第{}步兵师','Guards RD：近卫步兵师'), 'GRC':('近卫第{}步兵军','GRC：近卫步兵军'), 'Tank Bde.':('第{}坦克旅','Tank Bde.：坦克旅'), 'Guards Rifle Corps':('近卫第{}步兵军','Guards Rifle Corps：近卫步兵军')}
rows=[]; counts=collections.Counter()
for x in A:
 m=re.fullmatch(r'(\d+)\. (.+)',x['en'])
 if not m or m[2] not in rules:continue
 num,p=m.groups(); template,label=rules[p]; text=template.format(num)
 assert re.findall(r'\d+',text)==[num]
 rows.append(dict(n=x['n'],text=text,note=f'核对番号 {num}，{label}；按确认样本统一军制称谓。',state='保留' if text==x['zh'] else '改译')); counts[p]+=1
assert len({x['n'] for x in rows})==len(rows)
with out.open('w',encoding='utf8',newline='\n') as f:
 for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
print(len(rows),dict(counts),collections.Counter(x['state'] for x in rows))
