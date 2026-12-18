import sys, json, hashlib, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
import yaml
root=Path(r'E:\Steam\steamapps\common\Unity of Command 2\_packages')
out=Path(__file__).resolve().parent
files=sorted(p for p in root.rglob('*') if p.is_file() and len(p.relative_to(root).parts)>=4 and p.relative_to(root).parts[-3]=='localization' and p.relative_to(root).parts[-2] in ('eng','chi'))
entries={'eng':[], 'chi':[]}; issues=[]; manifest=[]
for p in files:
 rel=p.relative_to(root).as_posix(); lang=p.parent.name; data=p.read_bytes()
 manifest.append(dict(path=rel,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),language=lang))
 try:
  docs=list(yaml.compose_all(data.decode('utf-8-sig'), Loader=yaml.BaseLoader))
  for di,doc in enumerate(docs):
   if not isinstance(doc,yaml.MappingNode):
    issues.append(dict(type='non_mapping_document',file=rel,document=di+1)); continue
   def walk(node, path=()):
    for k,v in node.value:
     if not isinstance(k,yaml.ScalarNode):
      issues.append(dict(type='non_scalar_key',file=rel,line=k.start_mark.line+1)); continue
     parts=path+(k.value,)
     if isinstance(v,yaml.MappingNode):
      walk(v,parts); continue
     if not isinstance(v,yaml.ScalarNode):
      issues.append(dict(type='non_scalar_entry',file=rel,line=k.start_mark.line+1,id=parts[0],key_path=list(parts))); continue
     entry=dict(id=parts[0],key_path=list(parts),match_key=json.dumps(parts,ensure_ascii=False),text=v.value,file=rel,line=k.start_mark.line+1,value_line=v.start_mark.line+1,document=di+1,module=p.stem if lang=='eng' else p.relative_to(root).parts[0])
     entries[lang].append(entry)
     if not v.value: issues.append(dict(type='empty_value',language=lang,**entry))
   walk(doc)
 except Exception as e: issues.append(dict(type='parse_error',file=rel,error=str(e)))
indexes={lang:collections.defaultdict(list) for lang in entries}
for lang,arr in entries.items():
 for e in arr:indexes[lang][e['match_key']].append(e)
 for key,items in indexes[lang].items():
  if len(items)>1: issues.append(dict(type='duplicate_key',language=lang,id=key,occurrences=items))
rows=[]; stats=collections.defaultdict(collections.Counter)
for e in entries['eng']:
 candidates=indexes['chi'].get(e['match_key'],[]); s=stats[e['module']]; s['english_occurrences']+=1; s['matched_english_occurrences' if candidates else 'missing_chinese_occurrences']+=1
 rows.append(dict(id=e['id'],key_path=e['key_path'],en=e['text'],en_file=e['file'],en_line=e['line'],module=e['module'],zh_candidates=candidates))
 if not candidates: issues.append(dict(type='missing_chinese',id=e['id'],file=e['file'],line=e['line']))
for e in entries['chi']:
 if e['match_key'] not in indexes['eng']:
  rows.append(dict(id=e['id'],key_path=e['key_path'],en=None,en_file=None,en_line=None,module=None,zh_candidates=[e])); issues.append(dict(type='chinese_only',**e))
summary=dict(files=len(files),english_occurrences=len(entries['eng']),chinese_occurrences=len(entries['chi']),english_unique_keys=len(indexes['eng']),chinese_unique_keys=len(indexes['chi']),matched_english_occurrences=sum(x['matched_english_occurrences'] for x in stats.values()),missing_chinese_occurrences=sum(x['missing_chinese_occurrences'] for x in stats.values()),chinese_only_occurrences=sum(e['match_key'] not in indexes['eng'] for e in entries['chi']),issue_counts=dict(collections.Counter(i['type'] for i in issues)),modules={k:dict(v) for k,v in sorted(stats.items())})
assert summary['english_occurrences']==summary['matched_english_occurrences']+summary['missing_chinese_occurrences']
assert len(rows)==summary['english_occurrences']+summary['chinese_only_occurrences']
def dump(name,obj): (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def jsonl(name,arr):
 with (out/name).open('w',encoding='utf-8',newline='\n') as f:
  for x in arr:f.write(json.dumps(x,ensure_ascii=False)+'\n')
dump('files.json',manifest); dump('summary.json',summary); jsonl('inventory.jsonl',rows); jsonl('issues.jsonl',issues)
print(json.dumps(summary,ensure_ascii=False,indent=2))

