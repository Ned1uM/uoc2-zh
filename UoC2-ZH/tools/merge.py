from prepare import *
from layout import layout
import re,string,sys
from collections import Counter,defaultdict
def parts(s):
 return [(k,f,c) for _,k,f,c in string.Formatter().parse(s) if k is not None]
def controls(s):return re.findall(r'//|<[^>\n]+>|#[0-9a-fA-F]{6}|\x1b|\t|•',s)
def csvfile(name,headers,rows):
 with (W/'reports'/name).open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.writer(f);wr.writerow(headers);wr.writerows(rows)
def run(final_with_deferred=False, corrections=None):
 from review_cycle import snapshot, gate, LEGACY
 from project_status import load_project, require
 from check_queue import check
 rows, merged, added = snapshot()
 deferred=0
 if final_with_deferred:
  require(not any(r['review'] in ('待初审','待独立复核') for r in rows.values()), '仍有未复核词条')
  deferred=sum(n not in LEGACY and r['review']=='待裁决' for n,r in rows.items())
 fixes=sum(r['review'].startswith('待合并复核 ') for r in rows.values())-added
 cfg,_=load_project()
 supplements_sha256=None
 if corrections:
  from review_cycle import check_corrections
  from supplements import (check_dictionary_keys, check_stock_keys, reviewed_supplements,
                           supplement_fingerprint)
  version,digest=corrections
  # An approved working merge can precede any decision to number a candidate.
  draft=cfg.get('working_translation',{})
  unnumbered=(version==draft.get('scope_id') and digest==draft.get('scope_sha256')
              and re.fullmatch(r'[a-z][a-z0-9-]*',version))
  require(not final_with_deferred and (unnumbered or re.fullmatch(r'v\d+\.\d+\.\d+-rc\.\d+',version)),
          '旧项合并参数无效')
  file=W/'reports'/f'{version}-scope.json'
  require(sha(file)==digest,'旧项范围指纹不符')
  scope=read(file)
  if unnumbered:
   require(scope.get('purpose')=='working_translation' and scope.get('version')==version,
           '未编号合并必须绑定工作稿冻结范围')
  source=W/'translation_status.json'
  stable=read(W/'release'/cfg['stable']/'manifest.json')
  require(scope['version']==version and sha(source)==stable['status_sha256'],'候选号或稳定版工作稿不符')
  status=read(source)
  check_corrections(rows,merged,added,cfg,scope,{r['n']:r['text'] for r in status['entries']})
  inherited=stable.get('supplements_sha256')
  require(status.get('supplements_sha256')==inherited,'稳定版与工作稿的补缺指纹不符')
  supplements_sha256=supplement_fingerprint(version,inherited,scope.get('supplements_sha256'))
  if supplements_sha256 is not None:
   from build_candidate import baseline
   from delta import scan
   additions=reviewed_supplements(cfg['build'],supplements_sha256)
   original=scan()
   check_stock_keys(original,additions)
   _,stable_dictionary=baseline(cfg['stable'],cfg['build'])
   check_dictionary_keys(stable_dictionary,original['chi'],reviewed_supplements(cfg['build'],inherited))
 else:
  gate(merged, merged+added, cfg['stage'], deferred, fixes)
 check(complete=True,quiet=True)
 src,modules,approved=base()
 seen={};stats=defaultdict(Counter);issues=[];stage=Counter()
 for file in sorted((W/'batches').glob('*.jsonl')):
  for r in lines(file):
   n=r['n'];s=src[n];assert n not in seen,(n,file,seen.get(n));assert s['en']!=None
   assert r['state'] in ['改译','保留','存疑','暂无法处理'] and r['note'] and r['text'],(file,n)
   seen[n]=dict(r,batch=file.stem)
 for f in sorted((W/'batches').glob('*fix.json')):
  for n,r in read(f).items():
   assert int(n)==r['n'] and seen[int(n)]['batch'].startswith(f.name[0])
   seen[int(n)].update(r)
 rev={}
 for f in sorted((W/'reviews').glob('*.jsonl')):
  for r in lines(f):
   n=r['n'];assert n in seen and n not in rev,(f,n);rev[n]=f.stem
   seen[n]['review_note']=r['note']
   if 'text' in r:seen[n].update(text=r['text'],note=r['note'],state='保留' if r['text']==src[n]['zh'] else '改译')
   if 'state' in r:seen[n].update(state=r['state'],note=r['note'])
 pending=set()
 for f in sorted((W/'review_queue').glob('*.pending.jsonl')):
  for r in lines(f):
   n=r['n']
   assert n in seen and n not in rev and n not in pending and seen[n]['batch']!='A00' and r['state']=='存疑',(f,n)
   pending.add(n)
   seen[n].update(state='存疑',review_note=r['note'],note=r['note'])
 for n,s in src.items():
  s.update(review_note='',state='未审校',batch='',text=None,note='',review='待初审')
  if s['en'] is None:
   s.update(state='暂无法处理',review='结构已核对',note='中文独有复数形式，英文无同名分支。保留键型，待校对对应 default。')
   continue
  if n not in seen:continue
  r=seen[n];s.update(r)
  candidate=layout(s['en'],s['text'])
  if candidate!=s['text']:
   s.update(text=candidate,soft_wrap=True)
  if s['state'] in ['改译','保留']:s['state']='保留' if s['text']==s['zh'] else '改译'
  s['review']='试译已确认' if r['batch']=='A00' else '规则复核 R_units' if rev.get(n)=='R_units' else '独立复核 '+rev[n] if n in rev else '待独立复核'
  if s['state'] in ['存疑','暂无法处理']:s['review']='待裁决'
  t=s['text'];en=s['en']
  flags=[]
  try:
   if parts(t)!=parts(en):flags.append('格式字段')
  except ValueError:flags.append('花括号')
  if controls(t)!=controls(en):flags.append('控制符')
  if (t.count('\n'),t.endswith('\n'))!=(en.count('\n'),en.endswith('\n')):flags.append('换行')
  if not t.strip() and en.strip():flags.append('空白')
  if flags:
   issues.append([n,s['k'],','.join(flags),en,t]);s['format_flags']=flags
  stats[r['batch']][s['state']]+=1
  if n in rev or r['batch']=='A00':stats[r['batch']]['已复核']+=1
  stage[s['state']]+=1
 names={r['k']:r for r in src.values()}
 for n,s in src.items():
  if s['en'] is not None:continue
  d=names[s['k'].split('/')[0]+'/default']
  if d['state'] in ['保留','改译'] and s['zh']==d['zh']:
   s.update(text=d['text'],note='原值与中文 default 一致，随已审 default 同步；不计英文进度。',batch=d['batch'],review='随主分支联查')
 bymodule=defaultdict(Counter)
 for s in src.values():
  if s['en'] is not None:bymodule[s['module']][s['state']]+=1
 def write(f,x):f.write_text(json.dumps(x,ensure_ascii=False,indent=1)+'\n','utf8')
 total=sum(x['en']!=None for x in src.values());assert total==16805
 require(not issues and len(rev)+50==merged+added and len(seen)==total, '格式或进度异常，停止写入')
 for n,s in src.items():
  if s['en'] is not None:
   require(all(s[k]==rows[n][k] for k in ('k','en','zh','text','state','review_note')),f'分片与预览不一致 {n}')
 stage.setdefault('存疑',0)  # 离线对照页也要能读取零待决的快照。
 status=dict(build='25892462',source_hash=sha(B/'inventory/files.json'),total=total,covered=len(seen),unread=total-len(seen),reviewed=len(rev)+50,states=stage,modules=bymodule,entries=list(src.values()))
 if supplements_sha256 is not None:
  status['supplements_sha256']=supplements_sha256
 write(W/'translation_status.json',status)
 fields=['n','module','k','en','zh','text','state','review','batch','note','review_note','source','line','chi_line']
 heads=['序号','模块','键路径','英文原文','官方中文','精校候选','结论','复核','批次','依据','复核依据','英文来源','英文行','中文行']
 csvfile('comparison.csv',heads,([s[k] for k in fields] for s in src.values()))
 csvfile('questions.csv',heads,([s[k] for k in fields] for s in src.values() if s['en']!=None and s['state'] in ['存疑','暂无法处理']))
 csvfile('format.csv',['序号','键','问题','英文','候选'],issues)
 labels=['保留','改译','存疑','暂无法处理']
 cum=0;table=[]
 for k,c in sorted(stats.items()):
  cnt=sum(c[t] for t in labels);cum+=cnt;table.append([k,cnt,cum,total-cum,*[c[t] for t in labels],c['已复核']])
 csvfile('batches.csv',['批次','初审量','累计初审','尚未初审',*labels,'有复核或确认记录'],table)
 assert cum==len(seen)
 doc=['# 第二阶段进度','',f'本机 Build 25892462。英语分支共 {total:,} 条，已有初审记录 {cum:,} 条，未审 {total-cum:,} 条。初审中保留 {stage["保留"]:,}，改译 {stage["改译"]:,}，存疑 {stage["存疑"]:,}，暂无法处理 {stage["暂无法处理"]:,}。','','有复核或确认记录 '+str(len(rev)+50)+' 条，其中包括按番号规则核验的 '+str(sum(v=='R_units' for v in rev.values()))+' 条和确认样本 50 条。另有中文独有形式 36 条，不计入分母。格式差异待排查 '+str(len(issues))+' 条。安装及实测范围见[版本记录](../VERSION.md)，工作阶段见[项目状态](../PROJECT_STATUS.json)。','','[逐批统计](reports/batches.csv) · [完整对照](reports/comparison.csv) · [待裁决](reports/questions.csv) · [格式检查](reports/format.csv)','','以上为集中合并快照。实时验收进度见 `python -B -X utf8 tools/project_status.py`。','','| 模块 | 总数 | 初审 | 未审 | 保留 | 改译 | 存疑 | 暂无法处理 |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for m,c in sorted(bymodule.items()):
  doc.append('| '+' | '.join(map(str,[m,sum(c.values()),sum(c.values())-c['未审校'],c['未审校'],*[c[t] for t in labels]]))+' |')
 (W/'PROGRESS.md').write_text('\n'.join(doc)+'\n','utf8')
 print('\n'.join(doc[:5]));print(Counter(x[2] for x in issues))
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser()
 parser.add_argument('--apply',action='store_true',help='达到节点后集中写入工作稿')
 parser.add_argument('--final-with-deferred',action='store_true',help='用户明确批准后，仅在全部初审与独立复核完成时允许最终暂定项集中合并')
 parser.add_argument('--corrections',nargs=2,metavar=('SCOPE_ID','SCOPE_SHA256'),help='仅全量复核完成后按冻结的工作稿或候选范围与译文修正旧项')
 args=parser.parse_args()
 if args.corrections and (not args.apply or args.final_with_deferred):
  parser.error('--corrections 仅与 --apply 一起使用')
 if args.final_with_deferred and not args.apply:
  parser.error('--final-with-deferred 需与 --apply 同时使用')
 if args.apply:
  run(args.final_with_deferred,args.corrections)
 else:
  from review_cycle import progress
  progress()
