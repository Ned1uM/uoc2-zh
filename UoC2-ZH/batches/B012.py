import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={12624,12625,12628,12629,12630,12637,12649,12671,12672,12673,12674,12676,12677,12684,12686,12691,12717,12718,12733,12741,12742,12746,12747,12748,12756,12760,12761,12762,12765,12767,12811,12812,12814,12815,12820,12824,12861,12874,12877,12909,12911,12912,12925,12926,12927,12928,12932,12957,12958,12960,12961,12962,12963,12964,12976,12982,12983,12987,12988,12990,13002,13023,13045,13049,13066,13074,13075,13076,13091,13098,13102,13103,13105,13111,13117,13121,13122,13127,13145,13146,13147,13148,13156,13157,13161,13162,13163,13164,13165,13166,13167,13168,13169,13170,13171,13172,13173,13174,13175,13177,13179,13180,13183,13188,13196,13213,13214,13215,13216,13218,13219,13234,13235,13238,13248,13252,13254,13258,13269,13271,13281,13282,13284,13285,13286,13287,13289,13291,13292,13293}
changes={12623:('第30“塞巴达”步兵师','纠正原译引号错位。'),13227:('第3海军步兵师','Mar-ID 指海军步兵师。'),13228:('第3海军团','Marine Reg. 指海军团。'),13229:('第3海军团','Marine Rgt. 指海军团。'),13231:('第3山地步兵军','Mountain RC 指山地步兵军，原译误为装甲团。'),13232:('第3山地步兵军','Rifle Corps 按已确认样本译步兵军。'),13268:('美国第3装甲师A战斗指挥部','原文 CCA 为 A，原译误作 C。'),13256:('党卫军第3“骷髅”师','原译重复第3。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B012.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
