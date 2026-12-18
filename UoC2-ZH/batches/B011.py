import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]; done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={12055,12056,12058,12063,12088,12134,12139,12140,12167,12184,12196,12203,12204,12218,12231,12253,12254,12255,12256,12257,12262,12263,12264,12270,12277,12278,12282,12289,12290,12300,12311,12315,12316,12322,12323,12324,12333,12344,12348,12396,12401,12402,12403,12422,12425,12426,12427,12428,12429,12430,12439,12440,12442,12443,12444,12445,12447,12449,12451,12452,12453,12454,12456,12457,12459,12460,12461,12462,12463,12464,12467,12469,12472,12476,12477,12478,12480,12482,12487,12490,12492,12493,12506,12507,12511,12515,12518,12520,12521,12524,12525,12528,12529,12530,12533,12534,12536,12539,12540,12544,12547,12548,12549,12550,12555,12557,12559,12561,12562,12564,12565,12568,12570,12580,12581,12582,12583,12584,12585,12587,12588,12590,12591,12592,12593,12595,12596,12598}
changes={12053:('英国第24近卫旅','Gds 为近卫，原译遗漏。'),12522:('第2海军团','Marine 指海军，修正“海洋”。'),12441:('德文郡团第2营','Reg. 为团，原译误为旅。')}
batch=[x for x in A if x['n'] not in done][:200]; assert len(batch)==200 and (keep|set(changes)) <= {x['n'] for x in batch}
with Path('UoC2-ZH/batches/B011.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in batch:
  n=x['n']
  if n in changes:text,note=changes[n];state='改译'
  elif n in keep:text=x['zh'];note='对照英文核对番号及明确名称或编制，原译可保留。';state='保留'
  else:text=x['zh'];note='缩写、后缀或部队名称的对应关系待结合上下文核实，暂保留原译。';state='存疑'
  f.write(json.dumps(dict(n=n,text=text,note=note,state=state),ensure_ascii=False)+'\n')
print(len(batch),len(keep),len(changes))
