import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={14648,14650,14652,14653,14655,14657,14666,14681,14684,14695,14698,14699,14700,14713,14714,14716,14717,14718,14726,14727,14728,14734,14737,14742,14761,14777,14786,14797,14800,14804,14810,14815,14816,14818,14820,14823,14825,14828,14832,14833,14846,14863,14866,14867,14868,14874,14875,14878,14879,14886,14888,14889,14890,14891,14903,14904,14906,14907,14908,14919,14924,14928,14929,14930,14935,14936,14947,14951,14958,14961,14962,14963,14964,14965,14970,14971,14975,14976,14977,14978,14979,14987,14988,14989,14990,14993,14996,14997,14998,14999,15000,15001,15002,15003,15004,15005,15007,15009,15010,15011,15012}
changes={14649:('曼彻斯特团第8营','Reg. 是团，原译误为旅。'),14670:('近卫第8步兵旅','Rifle Bde. 按样本统一步兵旅。'),14877:('美国第9装甲师A战斗指挥部','CCA 为 A，原译误作 C。'),14983:('罗马尼亚第1山地旅','原译遗漏番号和山地旅。'),14985:('罗马尼亚第2山地旅','原译遗漏番号和山地旅。'),14986:('罗马尼亚第4山地旅','原译遗漏番号和山地旅。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B015.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
