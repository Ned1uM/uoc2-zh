import json
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B*.jsonl') for l in p.read_text(encoding='utf8').splitlines()}
keep={10375,10376,10379,10386,10391,10414,10448,10483,10495,10500,10509,10510,10520,10521,10528,10532,10533,10534,10535,10543,10591,10603,10607,10613,10616,10623,10638,10642,10643,10658,10659,10660,10670,10700,10708,10715,10718,10721,10740,10780,10781,10785,10791,10799,10807,10808,10822,10823,10824,10827,10828,10845,10846,10848,10853,10870,10873,10882,10897,10898,10906,10910,10930,10934,10942,10954,10961,10964,10973,10975,10980,10997,11008,11015,11018,11019,11023,11042,11050,11064,11066,11069,11078}
batch=[x for x in A if x['n'] not in done][:200];assert len(batch)==200 and keep <= {x['n'] for x in batch}
rows=[]
for x in batch:
 state='保留' if x['n'] in keep else '存疑'
 note='对照原文核对番号和明确的名称或编制，官方译文可保留。' if state=='保留' else '需核对缩写、编制、附加标记或专名与官方译文的对应关系；暂保留原译。'
 rows.append(dict(n=x['n'],text=x['zh'],note=note,state=state))
with Path('UoC2-ZH/batches/B008.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
print(len(rows),len(keep),200-len(keep))
