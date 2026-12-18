import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={15719,15720,15721,15722,15726,15731,15732,15733,15735,15736,15737,15738,15739,15773,15786,15789,15792,15793,15794,15796,15798,15803,15804,15816,15817,15818,15821,15822,15823,15825,15826,15827,15831,15832,15833,15834,15835,15836,15837,15840,15846,15847,15849,15850,15856,15857,15858,15860,15861,15863,15864,15865,15866,15870,15871,15872,15873,15874,15875,15876,15877,15879,15881,15882,15883,15884,15885,15886,15887,15888,15889,15890,15892,15893,15894,15895,15896,15897,15898,15899,15900,15901,15902,15903,15905,15906,15908,15912,15914,15915,15918,15919,15920,15921,15924,15925,15927,15928,15930,15932}
changes={15734:('第65步兵团第2营（空降）','Luftlande 指空降，原译误为德国空军。'),15787:('第4军','AK 为军，纠正军团。'),15788:('第4军（残部）','AK 为军，保留残部。'),15815:('意大利部队的一部','Elements 指部分部队，非元素。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B019.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对名称、编制及标识，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、编号关系或专名译法待核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
