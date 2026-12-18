import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={15013,15014,15015,15016,15017,15018,15019,15020,15021,15022,15023,15024,15025,15026,15027,15028,15029,15032,15033,15035,15045,15046,15047,15048,15049,15050,15051,15052,15054,15055,15064,15065,15066,15067,15068,15069,15070,15071,15072,15073,15074,15081,15082,15083,15084,15085,15086,15090,15091,15092,15093,15094,15095,15096,15097,15098,15099,15112,15113,15114,15115,15118,15119,15120,15121,15122,15123,15124,15125,15126,15127,15128,15129,15130,15131,15132,15133,15134,15135,15136,15137,15138,15139,15140,15141,15142,15144,15145,15146,15147,15148,15149,15150,15151,15152,15153,15154,15155,15158,15159,15179,15182,15185,15186,15187,15188,15189,15190,15191,15192,15194,15195,15196,15197,15208,15209,15212,15215,15218,15219,15221,15222,15227,15232,15237,15238,15242,15244,15246,15247,15248,15285,15286,15287,15288,15291,15296,15297}
changes={15063:('半人马（部分兵力）','parts 表示部分兵力，原译“零件”误解部队语境。'),15077:('罗马尼亚第2军','Corpul 为军，纠正军团。'),15078:('罗马尼亚第4军','Corpul 为军，纠正军团。'),15079:('罗马尼亚第7军','Corpul 为军，纠正军团。'),15080:('罗马尼亚第6军','Corpul 为军，纠正军团。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B016.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
