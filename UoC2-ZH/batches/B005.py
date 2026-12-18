import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[1234].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
rules=[(r'(\d+)\. & (\d+)\. Rifle Bde\.', '第{}和第{}步兵旅','两个步兵旅的番号均按原文保留。',None),(r'Divizia (\d+) \((\d+)\)','第{}师（{}）','师番号和括号数字照录，括号含义待核实。','存疑'),(r'Workers Btls\. \((\d+)\)','工人营（{}）','工人营及括号数字照录，括号含义待核实。','存疑'),(r'(\d+)\. Inf\. Reg\. \((\d+)\)','第{}步兵团（{}）','步兵团番号及括号数字照录，括号含义待核实。','存疑'),(r'(\d+)\. Gds Army \((\d+)\)','近卫第{}集团军（{}）','近卫集团军番号及括号数字照录，括号含义待核实。','存疑'),(r'(\d+)\. Army Reserves','第{}集团军预备队','Army Reserves 为集团军预备队，核对番号。',None),(r'Grenadier-Reg\. (\d+)','第{}掷弹兵团','德语 Grenadier-Reg. 为掷弹兵团，核对番号。',None),(r'PzBr\. (\d+)','第{}装甲旅','PzBr. 为装甲旅，核对番号。',None),(r'(\d+)\. Jg \(Tle\)','第{}猎兵师（部分兵力）','猎兵师的 Tle 指部分兵力，核对番号。',None),(r'(\d+)\. RD \(Mtn\)','第{}山地步兵师','山地步兵师，核对番号。',None),(r'(\d+)\. Infantry Reg\.','第{}步兵团','步兵团，核对番号。',None),(r'(\d+)\. Gyalogdandár','匈牙利第{}步兵旅','匈牙利语步兵旅，核对番号。',None),(r'(\d+)\. Hadosztály','匈牙利第{}师','匈牙利语师，核对番号。',None),(r'(\d+)\. divisjon','第{}师','divisjon 为师，核对番号。',None),(r'(\d+)\. Pěší Pluk','捷克第{}步兵团','捷克语步兵团，核对番号。',None),(r'Reg\. de Infantaria N\.º (\d+)','葡萄牙第{}步兵团','葡萄牙语步兵团，核对番号。',None),(r'Divizie (\d+) Infanterie','罗马尼亚第{}步兵师','罗马尼亚语步兵师，核对番号。',None),(r'Divizie (\d+) de Instructie','罗马尼亚第{}训练师','罗马尼亚语训练师，核对番号。',None),(r'Divizie (\d+)\. de Instructie','罗马尼亚第{}训练师','罗马尼亚语训练师，核对番号。',None),(r'BR (\d+)\. Bde','英国第{}旅','英国旅，核对番号。',None)]
rows=[];c=collections.Counter()
for x in A:
 if x['n'] in done:continue
 for pattern,template,note,state in rules:
  m=re.fullmatch(pattern,x['en'])
  if not m:continue
  text=template.format(*m.groups());assert re.findall(r'\d+',text)==list(m.groups())
  rows.append(dict(n=x['n'],text=text,note=note,state=state or ('保留' if text==x['zh'] else '改译')));c[pattern]+=1;break
assert len(rows)==len({r['n'] for r in rows})
with Path('UoC2-ZH/batches/B005.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(len(rows),dict(c),collections.Counter(r['state'] for r in rows))
