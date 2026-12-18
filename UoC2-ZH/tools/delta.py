"""Compare current game resources to the frozen workspace snapshot. Never update translations by ordinal."""
from prepare import *
import sys
sys.path.insert(0,str(B/'vendor'))
import yaml
def parse(data,label):
 root=yaml.compose(data,Loader=yaml.CSafeLoader)
 if root is None:
  if data.strip():raise ValueError(label)
  return {}
 out={}
 def walk(node,path):
  if not isinstance(node,yaml.MappingNode):raise ValueError((label,path))
  keys=set()
  for k,v in node.value:
   if not isinstance(k,yaml.ScalarNode) or k.value in keys:raise ValueError(('duplicate or invalid key',label,path,k.value))
   keys.add(k.value)
   key=path+(k.value,)
   if isinstance(v,yaml.MappingNode):
    if not v.value: raise ValueError(('empty mapping',key))
    walk(v,key)
   else:
    if not isinstance(v,yaml.ScalarNode) or not v.tag.endswith(':str') or not v.value:raise ValueError(('invalid value',key))
    out[key]=(v.value,k.start_mark.line+1,k.tag)
 walk(root,())
 return out
def scan():
 result={}
 for lang in ('eng','chi'):
  idx={};tops=set()
  files=sorted(P.glob('*/localization/'+lang+'/*.yml'))+sorted(P.glob('*/localization/'+lang+'/*.yaml'))
  if not files:raise FileNotFoundError(lang)
  for f in files:
   name=f.relative_to(P).as_posix()
   d=parse(f.read_bytes(),name)
   ids={k[0] for k in d}
   if tops&ids:raise ValueError(('duplicate top key',name,tops&ids))
   tops.update(ids)
   for key,(v,line,tag) in d.items():idx[key]=(v,name,line,tag)
  result[lang]=idx
 return result
def compare(old,new):
 for key in sorted(old.keys()|new.keys()):
  a=old.get(key);b=new.get(key)
  kind='新增' if not a else '删除' if not b else '变更' if a!=b else '未变'
  yield dict(key_path=key,change=kind,before=a,after=b)
def main():
 d=scan()
 old={tuple(x['key_path']):[x['en'],x['en_file'],x['zh_candidates'][0]['text'],x['zh_candidates'][0]['file']] for x in lines(B/'inventory/inventory.jsonl')}
 new={k:[*d['eng'].get(k,(None,None))[:2],*d['chi'].get(k,(None,None))[:2]] for k in d['eng'].keys()|d['chi'].keys()}
 for key in new:
  if key not in d['eng'] and key in old and old[key][0] is None:new[key][1]=old[key][1]
 changes=list(compare(old,new))
 dump(W/'reports/delta.jsonl',[r for r in changes if r['change']!='未变'])
 dump(W/'reports/requeue.jsonl',[r for r in changes if r['change'] in ('新增','变更')])
 print(collections.Counter(r['change'] for r in changes))
if __name__=='__main__':main()
