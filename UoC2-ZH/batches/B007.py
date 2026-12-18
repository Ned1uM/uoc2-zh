import json,re,collections
from pathlib import Path
A=[json.loads(l) for l in Path('UoC2-ZH/source/units.jsonl').read_text(encoding='utf8').splitlines()]
done={json.loads(l)['n'] for p in Path('UoC2-ZH/batches').glob('B00[123456].jsonl') for l in p.read_text(encoding='utf8').splitlines()}
rules={'Armoured Div.':('第{}装甲师','装甲师'),'Gebirgsbrigade':('第{}山地旅','山地旅'),'Guards RC':('近卫第{}步兵军','近卫步兵军'),'IND ID':('印度第{}步兵师','印度步兵师'),'MBr':('第{}机械化旅','机械化旅'),'NZ Bde':('新西兰第{}旅','新西兰旅'),'PzGrD (KG)':('第{}装甲掷弹兵师（战斗群）','装甲掷弹兵师战斗群'),'MR Bde':('第{}摩托化步兵旅','摩托化步兵旅'),'Guards Rifle Reg.':('近卫第{}步兵团','近卫步兵团'),'AUS Bde':('澳大利亚第{}旅','澳大利亚旅'),'Flak-Div.':('第{}高炮师','高炮师'),'Airborne Brigade':('第{}空降旅','空降旅'),'BR Abn Bde':('英国第{}空降旅','英国空降旅'),'BR Armd Bde.':('英国第{}装甲旅','英国装甲旅'),'FsjgD':('第{}空降猎兵师','空降猎兵师'),'GCD':('近卫第{}骑兵师','近卫骑兵师'),'Geb (Tle)':('第{}山地师（部分兵力）','山地师部分兵力'),'Leichte Brigade':('第{}轻装旅','轻装旅'),'LwFD (Ma)':('第{}空军野战师（主力）','空军野战师主力'),'NKVD RD':('内务人民委员部第{}步兵师','内务人民委员部步兵师'),'Support Group':('第{}支援群','支援群'),'East African Bde.':('东非第{}旅','东非旅'),'NKVD MRD':('内务人民委员部第{}摩托化步兵师','内务人民委员部摩托化步兵师'),'Indian Tank Bde.':('印度第{}坦克旅','印度坦克旅'),'VGrD (Ma)':('第{}国民掷弹兵师（主力）','国民掷弹兵师主力'),'Armd Rgt':('第{}装甲团','装甲团'),'CDN Bde':('加拿大第{}旅','加拿大旅'),'NZ Bde.':('新西兰第{}旅','新西兰旅'),'Para Reg.':('第{}伞兵团','伞兵团'),'BR. Armd':('英国第{}装甲师','英国装甲师')}
rows=[];c=collections.Counter()
for x in A:
 if x['n'] in done:continue
 m=re.fullmatch(r'(\d+)\. (.+)',x['en'])
 if not m or m[2] not in rules:continue
 n,p=m.groups();template,label=rules[p];text=template.format(n)
 assert re.findall(r'\d+',text)==[n]
 rows.append(dict(n=x['n'],text=text,note=f'核对番号 {n}；{p} 对应{label}。',state='保留' if text==x['zh'] else '改译'));c[p]+=1
assert len(rows)==len({r['n'] for r in rows})
with Path('UoC2-ZH/batches/B007.jsonl').open('w',encoding='utf8',newline='\n') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(len(rows),dict(c),collections.Counter(r['state'] for r in rows))
