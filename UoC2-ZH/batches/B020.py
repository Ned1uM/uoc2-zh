import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={15946,15947,15948,15949,15951,15952,15953,15955,15956,15957,15958,15959,15961,15963,15964,15965,15966,15967,15970,15976,15979,15980,15986,15989,15990,15992,15996,15997,16001,16005,16006,16007,16008,16010,16017,16018,16019,16020,16021,16022,16025,16026,16027,16028,16029,16031,16032,16033,16034,16035,16038,16039,16040,16041,16042,16044,16045,16046,16047,16048,16049,16050,16051,16052,16054,16055,16056,16057,16063,16064,16065,16066,16067,16068,16069,16070,16071,16073,16074,16075,16076,16077,16078,16080,16086,16088,16089,16090,16091,16092,16093,16095,16097,16098,16099,16100,16101,16102,16103,16104,16105,16106,16107,16108,16109,16113,16119,16120,16122,16123,16124,16126,16127,16128,16130,16131,16132,16136,16145,16146,16147,16148,16149,16150,16151,16152}
changes={15978:('第51军','AK 指军，纠正军团。'),15991:('第74军','AK 指军。'),15993:('第84军','AK 指军。'),15994:('第89军','AK 指军。'),15995:('第86军','AK 指军。'),16043:('摩托化步兵旅','Rifle Bde. 统一译步兵旅。'),16053:('墨西拿海军基地','Messina 是墨西拿，原译多出“塔”。'),16058:('新罗西斯克驻军','Novorossiysk 是新罗西斯克，原译误为诺沃西比尔斯克。'),16087:('第190坦克营','Panzer-Abt. 指坦克营。'),16135:('第206坦克营','PzAbt 指坦克营，原译误作突进师。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B020.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对名称、编制及标识，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、编号关系或专名译法待核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
