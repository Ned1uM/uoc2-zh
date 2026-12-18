"""Regenerate reviewed samples and evidence. No installation or changes to the game."""
from audit import w,g,p,read,write,parts,sha
from pathlib import Path
import csv, re, json, struct
from html import escape as h
from html.parser import HTMLParser
from collections import Counter
def fontwidth(weight):
 # OpenType hmtx advances via Unicode cmap format 12, no kerning/hinting.
 buf=(p/f'base/assets/fonts/NotoSansCJKsc-{weight}.otf').read_bytes()
 def u16(i):return struct.unpack_from('>H',buf,i)[0]
 def u32(i):return struct.unpack_from('>I',buf,i)[0]
 tables={buf[i:i+4]:u32(i+8) for i in range(12,12+16*u16(4),16)}
 off=tables[b'cmap'];sub=next(x for x in (off+u32(off+8+8*i) for i in range(u16(off+2))) if u16(x)==12)
 units=u16(tables[b'head']+18);n=u16(tables[b'hhea']+34)
 groups=[struct.unpack_from('>III',buf,sub+16+12*i) for i in range(u32(sub+12))]
 from bisect import bisect_right
 def glyph(ch):
  v=ord(ch);a,b,j=groups[bisect_right(groups,(v,0x110000,0))-1]
  assert a<=v<=b,ch
  return u16(tables[b'hmtx']+4*min(n-1,j+v-a))/units
 return lambda txt,size:round(sum(map(glyph,txt))*size,1)
sel=read('review/selection.json');draft=read('inventory/draft.json')
data=[line.split('|') for line in (w/'review/edits.txt').read_text('utf8').splitlines()]
assert len(data)==len(draft)==len(sel)==len({x['id'] for x in sel})==50
assert all(sha(p/x['path'])==x['sha256'] for x in read('inventory/files.json'))
inventory={tuple(x['key_path']):x for x in map(json.loads,(w/'inventory/inventory.jsonl').read_text('utf8').splitlines())}
out=[]; log=[]; tags=[]; spans=[]; fields=['词条 ID','英文原文','官方中文','精校译文','修改理由','英文来源','中文来源']
for i,(r,d,(no,translated,reason)) in enumerate(zip(sel,draft,data),1):
 assert int(no)==r['no']==d['no']==i and r['id']==d['id']
 assert r==dict(no=i,**inventory[tuple(r['key_path'])])
 translated=translated.replace(r'\n','\n')
 en=r['en'];z,=r['zh_candidates'];zh=z['text'];id='/'.join(r['key_path'])
 assert translated.strip() and reason and parts(en)==parts(translated) and en.count('\n')==translated.count('\n') and en.endswith('\n')==translated.endswith('\n'),i
 assert re.match(r'^[ •]*',en)[0]==re.match(r'^[ •]*',translated)[0]
 assert re.findall(r'<[^>]*>|#[0-9A-Fa-f]{6}|[\x00-\x09\x0b-\x1f]',en)==re.findall(r'<[^>]*>|#[0-9A-Fa-f]{6}|[\x00-\x09\x0b-\x1f]',translated)
 assert translated.format(*range(1,1+len(parts(en))))
 group=next(k for end,k in [(3,'菜单与存档'),(14,'司令部'),(23,'番号与目标'),(33,'机制提示'),(38,'教程'),(42,'人物与部队'),(50,'战史与简报')] if i<=end)
 tags.append(group)
 a=f"_packages/{r['en_file']}:{r['en_line']}";b=f"_packages/{z['file']}:{z['line']}"
 out.append([id,en,zh,translated,reason,a,b])
 log.append(dict(no=i,id=id,source_checked=True,decision='保留' if zh==translated else '改译',revised_after_draft=translated!=d['translation'],fields=len(parts(en)),newlines=en.count('\n'),format_ok=True))
for weight,nums in [('Bold',[4,5,6,8,9,10,11,12]),('Regular',[13,14,15,16,17])]:
 width=fontwidth(weight)
 for no in nums:
  size=15 if no<=12 else 14
  budget=96 if no==8 else 297 if 9<=no<=12 else 170 if no in (13,14) else None
  args={10:(5,),12:(3,),13:(12,),14:(12,5)}.get(no,())
  for col,name in [(2,'官方'),(3,'试译')]:
   txt=out[no-1][col].format(*args)
   spans.append(dict(no=no,version=name,text=txt,font=weight,size=size,width=width(txt,size),width150=width(txt,size*1.5),nominal_budget=budget))
write('widths.json',spans);write('review-log.json',log)
def csvout(name,rows):
 with (w/name).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
csvout('samples.csv',[fields,*out])
assert list(csv.reader((w/'samples.csv').open(encoding='utf-8-sig',newline='')))==[fields,*out]
c=read('evidence/crosscheck.json')
stats=[['英文模块','顶层 ID','英文分支','中文分支','匹配','缺中文','中文额外','重复路径','纯空白对','格式差异','换行数差异','原样相同','英文词段']]
for k,v in list(c['modules'].items())+[('合计',c['total'])]:
 n=v.get('en',0);stats.append([k,v.get('ids',0),n,n+v.get('zh_extra',0),v.get('matched',0),n-v.get('matched',0),v.get('zh_extra',0),0,*[v.get(f,0) for f in ['whitespace','format_diff','newline_diff','same','words']]])
assert all(sum(row[j] for row in stats[1:-1])==stats[-1][j] for j in range(1,len(stats[0])))
csvout('modules.csv',stats)
doc=(w/'review/template.html').read_text('utf8')
html=[]
for no,((id,en,zh,tr,why,a,b),group) in enumerate(zip(out,tags),1):
 def src(path):
  f,ln=path.rsplit(':',1)
  return f'<a href="{h((g/f).as_uri())}" title="{h(path)}">{Path(f).parent.name}/{Path(f).name} · L{ln}</a>'
 html.append(f'<tr id="s{no}" data-group="{group}"><td><b>{no:02d}　{group}</b><code>{h(id)}</code>{src(a)}{src(b)}</td><td lang="en">{h(en)}</td><td>{h(zh)}</td><td>{h(tr)}</td><td>{h(why)}</td></tr>')
doc=doc.replace('<!--ROWS-->','\n'.join(html)).replace('<!--OPTIONS-->',''.join(f'<option value="{k}">{k} · {n}</option>' for k,n in Counter(tags).items()))
(w/'index.html').write_text(doc,'utf8')
class Table(HTMLParser):
 def __init__(self):super().__init__();self.rows=[];self.active=False
 def handle_starttag(self,t,a):
  if t=='tr' and 'data-group' in dict(a):self.rows.append([])
  if t=='td':self.rows[-1].append('');self.active=True
 def handle_endtag(self,t):
  if t=='td':self.active=False
 def handle_data(self,s):
  if self.active:self.rows[-1][-1]+=s
test=Table();test.feed(doc)
assert len(test.rows)==len(out) and all(len(a)==5 and a[1:]==b[1:5] and b[0] in a[0] for a,b in zip(test.rows,out))
print('Checked',len(out),'IDs;',sum(x['fields'] for x in log),'fields;',sum(x['revised_after_draft'] for x in log),'revisions;',sum(x['decision']=='保留' for x in log),'retained;',len(stats)-2,'modules')
for s in spans:
 if s['version']=='试译':print(s['no'],s['text'],s['width'],s['nominal_budget'])
