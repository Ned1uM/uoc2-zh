"""In-memory YAML round trip of the working draft. No package or installation."""
from delta import *
from merge import parts,controls,csvfile
from supplements import STRING_TAG, check_stock_keys, reviewed_supplements
import re,unicodedata
def check(data,expected):
 d=parse(data,'preview')
 if set(d)!=set(expected):raise ValueError('keys')
 for k,(v,_,tag) in d.items():
  ref,typ=expected[k]
  if tag!=typ:raise ValueError('type')
  if parts(v)!=parts(ref):raise ValueError('fields')
  if controls(v)!=controls(ref):raise ValueError('controls')
  if v.count('\n')!=ref.count('\n') or v.endswith('\n')!=ref.endswith('\n'):raise ValueError('break')
  if v!=ref:raise ValueError('text')
 return d
def tests():
 expected={('a',):('x {0}', 'tag:yaml.org,2002:str')}
 for data,cause in [('{}','keys'),('a: x\na: y','duplicate'),('a: "x {1}"','fields'),('a: "x {0:.2f}"','fields'),('a: "x {0} //"','controls'),('a: "x {0}\\n"','break'),('a: null','invalid value'),('a: ""','invalid value')]:
  try:check(data.encode(),expected)
  except ValueError as exc:
   assert cause in str(exc),exc
  else:raise AssertionError(cause)
 x=list(compare({('a',):1,('b',):1,('c',):1},{('a',):1,('b',):2,('d',):3}))
 assert [i['change'] for i in x]==['未变','变更','删除','新增']
def render(*, status=None):
 tests()
 d=scan();s=read(W/'translation_status.json') if status is None else status
 rows=s['entries'];data={};expected={};risks=[]
 assert len(rows)==len(d['chi'])==len(set(r['k'] for r in rows))
 for r in rows:
  k=tuple(r['k'].split('/'));t=r['text']
  assert t and not r.get('format_flags') and r['zh']==d['chi'][k][0]
  assert r['en']==d['eng'].get(k,[None])[0]
  tag=d['chi'][k][3];expected[k]=(t,tag)
  if len(k)==1:data[k[0]]=t
  else:data.setdefault(k[0],{})[int(k[1]) if tag.endswith(':int') else k[1]]=t
  def width(v):return max(sum(2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in line) for line in v.split('\n'))
  flags=[]
  if width(t)>max(12,width(r['zh'])*1.25):flags.append('行宽增长')
  if re.search('[a-zA-Z]{3,}',re.sub(r'\{[^}]*\}','',t)):flags.append('拉丁字母')
  if r['en'] and re.findall('[0-9]+',t)!=re.findall('[0-9]+',r['en']):flags.append('数字差异')
  if flags:risks.append([r['n'],r['k'],'/'.join(flags),r['en'],t])
 additions=reviewed_supplements(s['build'],s['supplements_sha256']) if 'supplements_sha256' in s else {}
 if additions:
  check_stock_keys(d,additions)
  data.update(additions)
  expected.update({(key,):(text,STRING_TAG) for key,text in additions.items()})
 buf=yaml.dump(data,Dumper=yaml.CSafeDumper,encoding='utf-8',allow_unicode=True,sort_keys=False,default_style='"',width=100000)
 check(buf,expected)
 return rows,buf,expected,risks
def run():
 rows,buf,expected,risks=render()
 csvfile('screening.csv',['序号','键','线索','原文','候选'],risks)
 result=dict(entries=len(rows),yaml_roundtrip=True,invalid_samples_rejected=8,delta_cases=4,screening=collections.Counter(f for r in risks for f in r[2].split('/')),package_created=False,game_tested=False)
 if len(expected)!=len(rows):
  result.update(dictionary_entries=len(expected),supplements=len(expected)-len(rows))
 (W/'reports/preflight.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
 print(result)
if __name__=='__main__':run()

