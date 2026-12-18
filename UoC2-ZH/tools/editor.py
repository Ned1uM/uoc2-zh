from prepare import *
import re
def batch(name,modules,low,high,reason,edits='',unclear=()):
 rows=[r for m in modules.split() for r in lines(W/'source'/f'{m}.jsonl') if low<=r['n']<=high]
 edits=edits if isinstance(edits,dict) else {int(a):b.replace('~','\n') for a,b in [p.split(' ',1) for p in edits.strip().splitlines() if p.strip()]}
 assert not (set(edits)-{r['n'] for r in rows}),set(edits)-{r['n'] for r in rows}
 result=[]
 for r in rows:
  n=r['n'];t=edits.get(n,r['zh'])
  state='存疑' if n in unclear else '改译' if t!=r['zh'] else '保留'
  assert re.findall(r'\{[^}]*\}',t)==re.findall(r'\{[^}]*\}',r['en']),n
  result.append(dict(n=n,text=t,state=state,note=reason))
 print(name,len(result),collections.Counter(x['state'] for x in result))
 dump(W/'batches'/f'{name}.jsonl',result)
