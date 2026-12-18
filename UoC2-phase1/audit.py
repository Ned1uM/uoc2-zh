"""Phase 1 only. Run from any cwd with Python 3.14 and PyYAML. Reads game resources, never runs the game."""
import collections as c, hashlib, json, os, re, sys, string
from pathlib import Path
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w/'vendor'))
import yaml
g=Path(r'E:\Steam\steamapps\common\Unity of Command 2')
p=g/'_packages'
u=Path(os.environ['LOCALAPPDATA'])/'.uoc2'
ev=w/'evidence'
def write(name,data):
 (ev/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads((w/f).read_text('utf8'))
def parts(t):return [(name,fmt,conv) for _,name,fmt,conv in string.Formatter().parse(t) if name!=None]
def run():
 manifest=read('inventory/files.json')
 all_files={f.relative_to(p).as_posix() for f in p.glob('*/localization/*/*') if f.is_file() and f.parent.name in ['chi','eng']}
 assert all_files=={a['path'] for a in manifest}
 index={'eng':{},'chi':{}}
 modules={}; top={'eng':{},'chi':{}}; plural={'eng':{},'chi':{}}
 for a in manifest:
  f=p/a['path']; lang=a['language']; idx=index[lang]
  assert sha(f)==a['sha256']
  if lang=='eng': modules[f.stem]=c.Counter()
  docs=list(yaml.compose_all(f.read_bytes(),Loader=yaml.CSafeLoader))
  assert len(docs)==1 or f.stat().st_size==0
  def visit(node,keys=()):
   assert isinstance(node,yaml.MappingNode)
   seen=set()
   for k,v in node.value:
    assert k.value not in seen;seen.add(k.value)
    key=keys+(k.value,)
    if not keys:
     assert k.value not in top[lang]
     top[lang][k.value]=a['path']
     if lang=='eng':modules[f.stem]['ids']+=1
    if isinstance(v,yaml.MappingNode):
     plural[lang][k.value]=[(x.value,x.tag.split(':')[-1]) for x,_ in v.value]
     visit(v,key)
    else:
     assert isinstance(v,yaml.ScalarNode) and v.tag.endswith(':str') and v.value and key not in idx,(key,v.tag)
     idx[key]=(v.value,a['path'],k.start_mark.line+1)
  for doc in docs:visit(doc)
 assert top['chi'].keys()==top['eng'].keys()
 assert plural['eng'].keys()==plural['chi'].keys()
 assert all(('default','str') in variants for lang in plural.values() for variants in lang.values())
 write('plural-types.json',plural)
 rows=[json.loads(s) for s in (w/'inventory/inventory.jsonl').read_text('utf8').splitlines()]
 assert len(rows)==len(index['chi'])==len({tuple(r['key_path']) for r in rows})
 assert index['eng'].keys() <= index['chi'].keys()
 extras=[];differences=[]
 for r in rows:
  k=tuple(r['key_path']);z,=r['zh_candidates'];en=r['en'];zh=z['text']
  assert (zh,z['file'],z['line'])==index['chi'][k]
  if k not in index['eng']:
   assert en==None and k[0].startswith('idp_') and k[1] in ['2','3','4']
   extras.append(dict(path=k,zh=zh,line=z['line'],same_as_zh_default=zh==index['chi'][k[0],'default'][0]));continue
  assert (en,r['en_file'],r['en_line'])==index['eng'][k]
  m=modules[r['module']]
  m.update(en=1,matched=1,words=len(re.findall(r'[A-Za-z]+',en)),format_rows=int(bool(parts(en))),fields=len(parts(en)),same=int(en==zh),newline_diff=int(en.count('\n')!=zh.count('\n')))
  if parts(en)!=parts(zh):differences.append(k)
  if parts(en)!=parts(zh):m['format_diff']+=1
  if not en.strip() or not zh.strip():m['whitespace']+=1
 for a in extras:
  m=modules[Path(top['eng'][a['path'][0]]).stem];m['zh_extra']+=1
 total=sum(modules.values(),c.Counter())
 assert total['matched']==len(index['eng']) and total['ids']==len(top['eng'])
 write('crosscheck.json',dict(total=total,modules=modules,zh_extra=extras,format_differences=differences,whitespace=[(lang,k,*v) for lang in index for k,v in index[lang].items() if not v[0].strip()]))
 print(total, 'extra matches default',sum(a['same_as_zh_default'] for a in extras))
 selected={x['id'] for x in read('review/selection.json')}
 hits=c.defaultdict(list); others=c.defaultdict(list); packages=[];ext=c.Counter()
 for pack in sorted(p.iterdir(),key=lambda x:int(x.name[3:]) if x.name.startswith('dlc') else 0):
  keys=set();files=0;pics=0; labels=[]
  for f in pack.rglob('*'):
   if not f.is_file() or 'localization' in f.parts:continue
   ext[f.suffix]+=1
   if f.suffix.lower() in {'.png','.jpg','.jpeg','.dds'}:pics+=1
   if f.suffix!='.yml':continue
   files+=1;data=f.read_bytes()
   rel=f.relative_to(p).as_posix()
   for key in set(re.findall(rb'\bidp?_[A-Za-z0-9_]+',data)):
    name=key.decode('ascii');keys.add(name)
    if name in selected and len(hits[name])<6:
     hits[name].append([rel,data[:data.index(key)].count(b'\n')+1])
    if name not in top['eng'] and len(others[name])<2:others[name].append(rel)
   if len(labels)<5:
    for match in re.finditer(rb'(?m)^\s*(?:text|name_full|name_brief|description|title):[ \t]+(?!idp?_)([^\r\n]{3,140})$',data.replace(b'\r',b'')):
     val=match[1].decode('utf8','replace')
     if re.search('[A-Za-z]{3}',val) and val.strip() not in ['null','None','true','false']:labels.append([rel,val])
     if len(labels)>=5:break
  packages.append(dict(package=pack.name,campaigns=[d.name for d in sorted((pack/'data/campaigns').glob('*.usc'))],yml=files,pictures=pics,matched_ref_ids=len(keys&top['eng'].keys()),unresolved_tokens=len(keys-top['eng'].keys()),literal_candidates=labels))
 print(packages[0],sum(x['yml'] for x in packages),sum(x['pictures'] for x in packages),len(others))
 write('resources.json',dict(packages=packages,extensions=ext,example_hits=hits,unresolved=others))
 files=[g/'packages.yml',g/'lib/uoc2/paths.pyc',g/'lib/tools/localization.pyc',g/'lib/tools/yaml_.pyc',*list((g/'manual').glob('*9.pdf')),*list((g/'manual').glob('*九版.pdf')),g/'uoc2.exe']
 write('system.json',dict(hashes={f.relative_to(g).as_posix():sha(f) for f in files},local_entries=len(list((u/'_packages').iterdir())),workshop_entries=len(list((g.parents[1]/'workshop/content/809230').iterdir())),**{name:[(i,line.strip()) for i,line in enumerate((u/name).read_text('utf8').splitlines(),1) if re.search(regex,line)] for name,regex in [('settings.yml',r'^\s*(scale|language|width|height|fullscreen|borderless|ignore_system_ui_scaling):'),('log.txt',r'Installed packages:|uoc2.paths:412|Loading locale|Display 0:|Creating campaign')]}))
if __name__=='__main__':run()
