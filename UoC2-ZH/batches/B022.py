import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={16381,16382,16385,16386,16387,16388,16412,16416,16417,16442,16443,16444,16445,16446,16447,16448,16449,16451,16452,16453,16454,16455,16456,16457,16458,16461,16466,16467,16468,16469,16481,16485,16486,16487,16488,16489,16503,16504,16506,16508,16517,16518,16519,16520,16530,16531,16532,16535,16538,16539,16540,16543,16549,16550,16551,16552,16553,16554,16555,16556,16557,16558,16559,16560,16561,16562,16563,16564,16565,16566,16567,16568,16569,16570,16575,16576,16579,16580}
changes={16505:('索鲁姆驻军','Sollum 是索鲁姆，原译误为索契。'),16507:('苏塞驻军','Sousse 是苏塞，原译误为索鲁姆。'),16490:('第334警备营','Sich.Abt. 是警备营，原译误作突进师。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B022.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对名称、编制及标识，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、编号关系或专名译法待核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
