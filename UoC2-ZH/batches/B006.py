import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[12345].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
rules={'Jg':('第{}猎兵师','猎兵师'),'ID (bo)':('第{}步兵师（原地）','原地步兵师；bo 的作战用法待核实'),'ID (bo.)':('第{}步兵师（原地）','原地步兵师；bo 的作战用法待核实'),'PD NOVJ':('南斯拉夫人民解放军第{}步兵师','南斯拉夫人民解放军步兵师'),'pd NOVJ':('南斯拉夫人民解放军第{}步兵师','南斯拉夫人民解放军步兵师'),'SD':('第{}警备师','警备师'),'NRB':('第{}海军步兵旅','海军步兵旅'),'Sw ID':('瑞典第{}步兵师','Sw 国别缩写可能有歧义，待核实'),'GRE Rgt':('希腊第{}团','希腊团'),'JD':('第{}猎兵师','猎兵师'),'JgD':('第{}猎兵师','猎兵师'),'SA Bde.':('南非第{}旅','南非旅'),'GrR':('第{}掷弹兵团','掷弹兵团'),'Bde':('第{}旅','旅'),'Abn. Corps':('第{}空降军','空降军'),'Division':('第{}师','师'),'Guards TC':('近卫第{}坦克军','近卫坦克军'),'Mech Corps':('第{}机械化军','机械化军'),'MRR':('第{}摩托化步兵团','摩托化步兵团'),'RTR':('第{}皇家坦克团','皇家坦克团'),'BR Bde':('英国第{}旅','英国旅'),'Prikaati':('第{}旅','芬兰语旅')}
rows=[];c=collections.Counter()
for x in A:
 if x['n'] in done:continue
 m=re.fullmatch(r'(\d+)\. (.+)',x['en'])
 if not m or m[2] not in rules:continue
 n,p=m.groups();template,label=rules[p];text=template.format(n)
 assert re.findall(r'\d+',text)==[n]
 state='存疑' if p in ('ID (bo)','ID (bo.)','Sw ID') else ('保留' if text==x['zh'] else '改译')
 rows.append(dict(n=x['n'],text=text,note=f'核对番号 {n}；{p} 对应{label}。',state=state));c[p]+=1
assert len(rows)==len({r['n'] for r in rows})
with Path('UoC2-ZH/batches/B006.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(len(rows),dict(c),collections.Counter(r['state'] for r in rows))
