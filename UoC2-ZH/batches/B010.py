import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={11548,11552,11553,11554,11555,11559,11560,11565,11566,11567,11568,11575,11581,11584,11587,11590,11591,11592,11598,11599,11600,11603,11607,11608,11609,11610,11611,11612,11614,11619,11621,11624,11627,11628,11629,11631,11632,11633,11634,11635,11637,11645,11646,11649,11654,11655,11664,11665,11668,11671,11672,11673,11674,11675,11676,11679,11683,11684,11685,11689,11698,11702,11708,11711,11715,11716,11724,11726,11727,11728,11729,11731,11733,11734,11735,11736,11737,11743,11749,11759,11772,11775,11782,11791,11840,11841,11845,11865,11866,11877,11892,11896,11900,11904,11914,11915,11916,11920,11924,11926,11927,11935,11944,11945,11947,11949,11953,11955,11958,11962,11966,11968,11971,11979,11980,11981,11983,11988,11995,12006,12011,12012,12018,12044}
changes={11578:('第1海军步兵师','Mar-ID 为海军步兵师，纠正“海洋”。'),11579:('第1海军团','Marine 指海军，纠正“海洋”。'),11582:('第1山地旅','Mtn. 为山地，纠正“山脉”。'),11898:('第226山地团','Mtn 为山地，纠正“山脉”。')}
batch=[x for x in A if x['n'] not in done][:200]; assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B010.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes),200-len(keep)-len(changes))
