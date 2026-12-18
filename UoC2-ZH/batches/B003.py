import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[12].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
patterns=[(r'(\d+)\. Army \((\d+)\)', '第{}集团军（{}）','Army 为集团军；括号数字照录，具体含义待核实。','存疑'),(r'(\d+)\. RD \((\d+)\)','第{}步兵师（{}）','RD 为步兵师；括号数字照录，具体含义待核实。','存疑'),(r'(\d+)\. ID \((\d+)\)','第{}步兵师（{}）','ID 为步兵师；括号数字照录，具体含义待核实。','存疑'),(r'(\d+)\. ID \(-\)','第{}步兵师（-）','ID 为步兵师；保留减号，具体含义待核实。','存疑'),(r'(\d+)\. Rifle Bde\.', '第{}步兵旅','Rifle Bde. 为步兵旅，核对番号。',None), (r'(\d+)\. Rifle Corps','第{}步兵军','Rifle Corps 为步兵军，核对番号。',None), (r'IR\. (\d+)','第{}步兵团','IR 为步兵团，核对番号。',None),(r'Infanterie-Reg\. (\d+)','第{}步兵团','Infanterie-Reg. 为步兵团，核对番号。',None),(r'Pzgr-Reg\. (\d+)','第{}装甲掷弹兵团','Pzgr-Reg. 为装甲掷弹兵团，核对番号。',None),(r'Fjg-Reg\. (\d+)','第{}伞兵团','Fjg-Reg. 为伞兵团，核对番号。',None),(r'(\d+)\. Pehotna Divizija','保加利亚第{}步兵师','Pehotna Divizija 为保加利亚步兵师，核对番号。',None),(r'Divizia (\d+) Infanterie','罗马尼亚第{}步兵师','罗马尼亚语步兵师，核对番号。',None),(r'(\d+) Dywizja Piechoty','波兰第{}步兵师','波兰语步兵师，核对番号。',None),(r'(\d+)\. Dywizja Piechoty','波兰第{}步兵师','波兰语步兵师，核对番号。',None),(r'(\d+)\. divisioona','第{}师','芬兰语师，核对番号。',None),(r'(\d+)\. Divisioona','第{}师','芬兰语师，核对番号。',None),(r'Divizia (\d+)','第{}师','罗马尼亚语师，核对番号。',None),(r'(\d+)\. Divizija','第{}师','Divizija 为师，核对番号。',None),(r'(\d+)a División','第{}师','División 为师，核对番号。',None),(r'unit_(\d+)','单位_{}','占位名称与编号照录。',None)]
rows=[]; c=collections.Counter()
for x in A:
 if x['n'] in done:continue
 for pattern,template,note,state in patterns:
  m=re.fullmatch(pattern,x['en'])
  if not m: continue
  text=template.format(*m.groups()); assert re.findall(r'\d+',text)==list(m.groups())
  rows.append(dict(n=x['n'],text=text,note=note,state=state or ('保留' if text==x['zh'] else '改译'))); c[pattern]+=1;break
assert len({r['n'] for r in rows})==len(rows)
with Path('UoC2-ZH/batches/B003.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(len(rows),dict(c),collections.Counter(x['state'] for x in rows))
