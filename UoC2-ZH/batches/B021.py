import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()];done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={16153,16154,16155,16156,16158,16159,16160,16161,16163,16164,16165,16166,16167,16168,16169,16171,16172,16173,16174,16175,16176,16177,16178,16179,16180,16181,16182,16183,16184,16187,16188,16189,16190,16191,16192,16193,16194,16195,16196,16197,16198,16199,16200,16209,16210,16213,16214,16224,16226,16227,16228,16229,16230,16234,16235,16236,16237,16238,16239,16240,16241,16242,16243,16244,16245,16261,16262,16263,16274,16276,16282,16283,16284,16285,16286,16287,16288,16289,16290,16291,16292,16293,16294,16295,16296,16297,16298,16299,16300,16301,16302,16303,16304,16321,16323,16324,16325,16326,16329,16330,16336,16337,16342,16343,16378,16379}
changes={16185:('第106装甲旅','Pz.Br. 为装甲旅；原译误加英国并误作师。'),16201:('第10装甲掷弹兵旅','Pzgr-Brig. 为装甲掷弹兵旅，原译遗漏掷弹兵。'),16208:('第1“HG”装甲掷弹兵团','HG 为名称缩写，不能误译为集团军群。'),16212:('第2“HG”装甲掷弹兵团','HG 为名称缩写，不能误译为集团军群。')}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B021.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对名称、编制及标识，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、编号关系或专名译法待核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
