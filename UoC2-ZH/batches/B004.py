import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[123].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
rules={'RR':('第{}步兵团','步兵团'), 'RB':('第{}步兵旅','步兵旅'),'KG':('第{}战斗群','战斗群'),'RCT':('第{}团战斗队','团战斗队'),'ID (mot.)':('第{}摩托化步兵师','摩托化步兵师'),'ID (Tle.)':('第{}步兵师（部分兵力）','步兵师部分兵力'),'LwFD':('第{}空军野战师','空军野战师'),'LWF':('第{}空军野战师','空军野战师'),'TB':('第{}坦克旅','坦克旅'),'MC':('第{}机械化军','机械化军'),'FjD':('第{}空降猎兵师','空降猎兵师'),'VGrD':('第{}国民掷弹兵师','国民掷弹兵师'),'DNO':('第{}民兵师','民兵师'),'Abn. Bde.':('第{}空降旅','空降旅'),'Guards CD':('近卫第{}骑兵师','近卫骑兵师'),'Infantry Reg.':('第{}步兵团','步兵团'),'Glider Reg.':('第{}滑翔机团','滑翔机团'),'TBr':('第{}坦克旅','坦克旅'),'Guards RB':('近卫第{}步兵旅','近卫步兵旅'),'Indian ID':('印度第{}步兵师','印度步兵师'),'CDN ID':('加拿大第{}步兵师','加拿大步兵师'),'GCC':('近卫第{}骑兵军','近卫骑兵军'),'Guards Cav Corps':('近卫第{}骑兵军','近卫骑兵军'),'US Abn':('美国第{}空降师','美国空降师'),'Army Reserves':('第{}集团军预备队','集团军预备队'),'East Africa Bde.':('东非第{}旅','东非旅'),'BR Armd Bde':('英国第{}装甲旅','英国装甲旅'),'Navy Bde.':('第{}海军旅','海军旅')}
rows=[];c=collections.Counter()
for x in A:
 if x['n'] in done:continue
 m=re.fullmatch(r'(\d+)\. (.+)',x['en'])
 if not m or m[2] not in rules: continue
 n,p=m.groups();template,label=rules[p];text=template.format(n)
 assert re.findall(r'\d+',text)==[n]
 rows.append(dict(n=x['n'],text=text,note=f'核对番号 {n}；{p} 对应{label}。',state='保留' if text==x['zh'] else '改译'));c[p]+=1
assert len(rows)==len({r['n'] for r in rows})
with Path('UoC2-ZH/batches/B004.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(len(rows),dict(c),collections.Counter(r['state'] for r in rows))
