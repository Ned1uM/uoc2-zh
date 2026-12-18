"""Offline tests for the frozen build. No game execution."""
from merge import W,read,parts
from collections import defaultdict,Counter
from datetime import datetime
import json
rows=read(W/'translation_status.json')['entries']
groups=defaultdict(dict)
coverage=defaultdict(Counter)
text={}
for r in rows:
 text[r['n']]=r['text']
 if r['k'].startswith('idp_'):
  key,form=r['k'].split('/')
  assert form not in groups[key]
  groups[key][form]=r['text']
 if r['module'] in ('menus','ui','reminders') and r['en'] is not None:
  coverage[r['module']][r['review'].split()[0]]+=1
cases=0
for key,forms in groups.items():
 assert set(forms.values())=={forms['default']},key
 for v in (0,1,2,3,4,12):
  t=forms.get(str(v),forms['default'])
  args=[v,97][:len(parts(t))]
  s=t.format(*args)
  assert all(str(x) in s for x in args),(key,s)
  if len(args)==2:assert s.index(str(v))<s.index('97')
  cases+=1
pairs=[(199,5220,6822,8033),(6820,8022),(5171,8001),(5141,8003,10138),
       (8053,8128,9781,9782,9976),(8050,9785,9786,9975),(8173,9968),
       (8057,10074),(8058,9763,10083),(9280,5177)]
for seq in pairs:assert len({text[n] for n in seq})==1,seq
date=datetime(1944,6,6)
assert text[9711].format(date)==rows[9710]['en'].format(date)
for n in (5228,5233,9847,9905,9906,9992):
 vals=['ARG'+str(i) for i in range(len(parts(text[n])))]
 rendered=text[n].format(*vals)
 pos=[rendered.index(v) for v in vals]
 assert pos==sorted(pos),n
out=dict(coverage=coverage,plural_groups=len(groups),plural_cases=cases,shared_labels=len(pairs),format_examples=7,game_tested=False)
print(out)
(W/'reports/interface.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
