import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={11101,11122,11123,11127,11130,11132,11134,11140,11158,11159,11171,11199,11202,11209,11211,11214,11229,11233,11235,11236,11243,11244,11261,11265,11266,11269,11273,11276,11277,11282,11283,11284,11285,11286,11291,11295,11296,11297,11299,11319,11323,11329,11360,11361,11364,11365,11366,11367,11369,11380,11396,11400,11401,11404,11405,11406,11412,11413,11417,11428,11429,11434,11438,11439,11441,11442,11444,11447,11452,11454,11455,11456,11457,11458,11459,11460,11462,11465,11466,11467,11468,11471,11472,11474,11477,11480,11481,11483,11485,11486,11487,11489,11498,11499,11513,11517,11518,11525,11530,11543,11544,11545}
changes={11128:('第16“萨沃纳”步兵团','原文番号为16，纠正原译15。'),11453:('第1骑兵部队','Cavalry 指骑兵，原译为装甲部队。'),11488:('第1空降猎兵团','Fjg. Rgt. 指空降猎兵团，原译误为要塞团。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B009.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes),200-len(keep)-len(changes))
