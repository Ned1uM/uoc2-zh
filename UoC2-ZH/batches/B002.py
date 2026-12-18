import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for l in Path('UoC2-ZH/batches/B001.jsonl').read_text(encoding='utf8').splitlines()}
rules={'CD':('第{}骑兵师','骑兵师'),'TD':('第{}坦克师','坦克师'),'TC':('第{}坦克军','坦克军'),'PzD':('第{}装甲师','装甲师'),'MD':('第{}摩托化师','摩托化师'),'Infantry Bde.':('第{}步兵旅','步兵旅'),'Rifle Reg.':('第{}步兵团','步兵团'),'Rifle Division':('第{}步兵师','步兵师'),'Tank Corps':('第{}坦克军','坦克军'),'Guards Tank Corps':('近卫第{}坦克军','近卫坦克军'),'GTC':('近卫第{}坦克军','近卫坦克军'),'BR ID':('英国第{}步兵师','英国步兵师'),'US Armd':('美国第{}装甲师','美国装甲师'),'BR Armd':('英国第{}装甲师','英国装甲师'),'Armoured Bde.':('第{}装甲旅','装甲旅'),'Naval Bde.':('第{}海军旅','海军旅'),'Indian Bde.':('印度第{}旅','印度旅'),'Australian Bde.':('澳大利亚第{}旅','澳大利亚旅'),'Airborne Reg.':('第{}空降团','空降团'),'VGD':('第{}国民掷弹兵师','国民掷弹兵师'),'PzGrD':('第{}装甲掷弹兵师','装甲掷弹兵师'),'IR':('第{}步兵团','步兵团'),'GrD':('第{}掷弹兵师','掷弹兵师'),'Fortified Region':('第{}筑垒地域','筑垒地域'),'Guards Mech Corps':('近卫第{}机械化军','近卫机械化军'),'GMC':('近卫第{}机械化军','近卫机械化军'),'GRC':('近卫第{}步兵军','近卫步兵军')}
# German Tle = Teile (elements); Ma = Masse (main body); KG = Kampfgruppe.
for code,base in [('ID','步兵师'),('PzD','装甲师'),('GrD','掷弹兵师')]:
 for suffix,zh in [('Tle','部分兵力'),('Ma','主力'),('KG','战斗群'),('Rst','残部')]:rules[code+' ('+suffix+')']=('第{}'+base+'（'+zh+'）',base+'，'+suffix+' 表示'+zh)
rows=[]; counts=collections.Counter()
for x in A:
 if x['n'] in done:continue
 m=re.fullmatch(r'(\d+)\. (.+)',x['en'])
 if not m or m[2] not in rules:continue
 num,p=m.groups(); template,label=rules[p]; text=template.format(num)
 assert re.findall(r'\d+',text)==[num]
 rows.append(dict(n=x['n'],text=text,note=f'核对番号 {num}；{p} 对应{label}。',state='保留' if text==x['zh'] else '改译'));counts[p]+=1
assert len({x['n'] for x in rows})==len(rows)
with Path('UoC2-ZH/batches/B002.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
print(len(rows),dict(counts),collections.Counter(x['state'] for x in rows))
