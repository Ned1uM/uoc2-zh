import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={13950,13954,13956,13967,13971,13973,13977,13979,13981,13987,13991,13995,13997,13999,14000,14001,14005,14006,14012,14013,14019,14033,14035,14036,14053,14054,14068,14076,14077,14092,14093,14107,14108,14124,14133,14135,14142,14166,14173,14174,14175,14179,14182,14183,14184,14185,14187,14193,14195,14207,14208,14219,14225,14243,14245,14246,14248,14264,14266,14268,14269,14270,14271,14275,14283,14308,14312,14314,14322,14324,14339,14349,14364,14385,14392,14404,14405,14423,14425,14428,14431,14434,14435,14436,14437,14438,14441,14445,14452,14460,14461,14474,14483,14484,14487,14497,14500,14501,14502,14503,14509,14514,14517,14518,14519,14520,14521,14522,14523,14524,14527,14551,14555,14559,14571,14574,14575,14581,14591,14592,14601,14613,14615,14621,14636,14642,14647}
changes={13968:('波兰第5“克雷索瓦”步兵师','Kresowa 名称与同单位相邻项一致，原译误作格但斯克。'),14030:('第61“特伦托”摩托化步兵团','Trento 是特伦托，原译误为西西里。'),14031:('第61“特伦托”步兵团','Trento 是特伦托。'),14045:('第62“特伦托”摩托化步兵团','Trento 是特伦托。'),14046:('第62“特伦托”步兵团','Trento 是特伦托。'),14101:('第65“的里亚斯特”摩托化步兵团','Trieste 是的里亚斯特。'),14115:('第66“的里亚斯特”摩托化步兵团','Trieste 是的里亚斯特。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B014.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
