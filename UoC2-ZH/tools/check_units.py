from prepare import *
import re
refs=read(W/'reports/unit_refs.json')
patterns={}
def rule(forms,template):
 for form in forms.split('|'):patterns[form]=template
rule('RD|ID|Rifle Division|DI','第{}步兵师')
rule('Army','第{}集团军')
rule('Guards Army|Gds Army','近卫第{}集团军')
rule('Guards Tank Army','近卫第{}坦克集团军')
rule('Guards CC','近卫第{}骑兵军')
rule('CC','第{}骑兵军')
rule('TC|Tank Corps','第{}坦克军')
rule('Guards Tank Corps|GTC','近卫第{}坦克军')
rule('GMC|Guards Mech Corps|Guards MC','近卫第{}机械化军')
rule('MC','第{}机械化军')
rule('GRC|Guards Rifle Corps|Guards RC','近卫第{}步兵军')
rule('Rifle Corps|RC','第{}步兵军')
rule('RR|Rifle Reg.|IR|Inf. Reg.','第{}步兵团')
rule('Regiment|Reg.','第{}团')
rule('GRD|Guards RD','近卫第{}步兵师')
rule('Tank Bde.','第{}坦克旅')
rule('Rifle Bde.|RB|Infantry Bde.','第{}步兵旅')
rule('Sw ID','瑞士第{}步兵师')
rule('US ID','美军第{}步兵师')
rule('BR ID','英军第{}步兵师')
rule('US Armd','美军第{}装甲师')
rule('BR Armd','英军第{}装甲师')
rule('CD','第{}骑兵师')
rule('TD','第{}坦克师')
rule('MD','第{}摩托化师')
rule('PzD','第{}装甲师')
rule('LD','第{}轻型师')
rule('PzGrD','第{}装甲掷弹兵师')
rule('GrD','第{}掷弹兵师')
rule('VGD|VGrD','第{}国民掷弹兵师')
rule('UR|FR|Fortified Region','第{}筑垒地域')
rule('LwFD','第{}空军野战师')
rule('Geb. Reg.','第{}山地团')
rule('Jäg. Reg.','第{}猎兵团')
rule('Jäger','第{}猎兵师')
rule('Guards DNO','近卫第{}民兵师')
rule('Sich','第{}警备师')
rule('Bde Grp.','第{}旅群')
rule('DLM','第{}轻机械化师')
rule('DIF','第{}要塞步兵师')
rule('DM','第{}摩托化师')
rule('Hadosztály','匈牙利第{}师')
rule('Sw. GebirgsDiv.','瑞士第{}山地师')
rule('Dragon-Reg.','第{}龙骑兵团')
rule('Airborne Reg.','第{}空降团')
rule('Armoured Bde.','第{}装甲旅')
rule('Indian Bde.','印度第{}旅')
rule('Australian Bde.','澳大利亚第{}旅')
rule('Naval Bde.','第{}海军旅')
suffix={'bo':'固定守备','bo.':'固定守备','Mtn':'山地','Mtn.':'山地','Tle':'部分兵力','KG':'战斗群','Ma':'主力','Rst':'残部','-':'−','Ad hoc':'临时组建','mot.':'摩托化','Remnants':'残部'}
special={'Divizia N':'罗马尼亚第{}师','Cav. Group N':'第{}骑兵集群','Brig. N Cav.':'罗马尼亚第{}骑兵旅','V.St. Btl.':'国民突击队营','Workers Btls.':'工人营','Äuß-Vtg-Zone':'外围防御带','Alarm Btl.':'应急营','Div.Nr. N':'第{}师','Ne Div.':'第{}师','Ne DI':'第{}步兵师','Ne DI (R)':'第{}预备步兵师','Festungstruppen N':'第{}要塞部队','Schützen-Reg. N':'第{}步兵团','Sich. Gr.':'警备群','Sich.':'警备部队','Pzgr-Reg. N':'第{}装甲掷弹兵团','Grupul N VM':'第{}山地集群','Nº Reg. bersaglieri':'第{}轻步兵团'}
result=[]
for r in lines(W/'source/units.jsonl'):
 en=r['en'].strip();base=en;end=''
 while (m:=re.search(r' \(([^()]+)\)$',base)) and (m[1] in suffix or re.fullmatch(r'\d+(?:/\d+)?',m[1])):
  end='（'+suffix.get(m[1],m[1])+'）'+end;base=base[:m.start()]
 if base.endswith(('RD a','CD a')):base=base[:-2];end=' a'+end
 key=re.sub(r'\d+','N',base)
 if (m:=re.fullmatch(r'(\d+)\. (.*)',base)) and m[2] in patterns:
  text=patterns[m[2]].format(m[1])
 elif key in special:text=special[key].format(*re.findall(r'\d+',base))
 else:continue
 types=refs.get(r['k'],[])
 if base.endswith((' CC',' CD',' RC',' GRC',' MC',' FR',' UR',' MD',' RD',' Army')) and types and not any(t.startswith('sov_') for t in types):continue
 if base.endswith('Sw ID') and not any(t.startswith('sws_') for t in types):continue
 text+=end
 assert re.findall(r'\d+',text)==re.findall(r'\d+',en)
 result.append(dict(n=r['n'],text=text,note='按完整英文番号与军制规则复核，保留尾注及分队序号。关联类型 '+', '.join(types[:2])))
dump(W/'reviews/R_units.jsonl',result)
print('verified',len(result))
