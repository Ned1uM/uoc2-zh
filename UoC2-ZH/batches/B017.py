import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={15301,15302,15303,15304,15305,15306,15307,15308,15309,15310,15311,15312,15313,15314,15315,15317,15318,15319,15320,15324,15325,15326,15327,15328,15329,15361,15362,15363,15364,15365,15366,15372,15373,15375,15376,15377,15378,15379,15380,15381,15382,15383,15384,15385,15386,15387,15388,15392,15393,15394,15395,15396,15400,15401,15402,15403,15404,15418,15419,15420,15427,15428,15429,15430,15431,15432,15433,15434,15435,15436,15437,15438,15439,15440,15441,15448,15449,15450,15451,15452,15453,15454,15455,15457,15458,15460,15461,15462,15463,15466,15469,15470,15471,15474,15475,15476,15494}
changes={15398:('第1和第3空降猎兵团','原译将第1误作第11。'),15421:('原波兰第1集团军','Army 为集团军，原译军团不符。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B017.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对名称、编制及标识，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写或专名及其编制关系待核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
