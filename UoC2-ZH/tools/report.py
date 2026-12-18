from prepare import *
import re
s=read(W/'translation_status.json')
rows=s['entries']
assert len(rows)==16841 and len(set(r['k'] for r in rows))==len(rows)
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>统一指挥 II · 精校工作台</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#233a33;background:#f5f4eb;font:15px/1.7 "Microsoft YaHei",sans-serif}header{background:#153f37;color:white;padding:25px 4vw;border-top:5px solid #bfa261}header small{letter-spacing:2px;color:#f4d899}h1{font:600 31px/1.4 SimSun,serif;margin:8px 0}a{color:#ffe4a4;margin-right:20px}main{margin:auto;width:93%}nav{position:sticky;top:0;background:#f5f4eb;display:flex;gap:8px;flex-wrap:wrap;padding:14px 0}input,select,button{padding:7px 10px;border:1px solid #a5b2a9;color:inherit;background:white;border-radius:4px;font:inherit}button{cursor:pointer}input{width:min(320px,100%)}article{padding:16px 20px;background:white;margin:0 0 12px;border-left:4px solid #bba361}b{display:block;overflow-wrap:anywhere}small{color:#667769}section{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}p{white-space:pre-wrap;overflow-wrap:anywhere;margin:9px 0}strong{display:block;font-size:13px;color:#916137}p:last-child{color:#07594e}output{align-self:center}button:disabled{opacity:.45}@media(max-width:850px){section{display:block}nav{position:static}}
</style><header><small>UNITY OF COMMAND II　 /　BUILD 25892462　 /　第二阶段</small><h1>简体中文精校 · 审校工作台</h1>
<div>__PROGRESS__　·　仅供审阅，未安装</div><a href="PROGRESS.md">模块进度</a><a href="GLOSSARY.md">术语表</a><a href="reports/comparison.csv">全部对照</a><a href="reports/questions.csv">待裁决</a></header><main>
<nav><input type=search id=q placeholder="查找英文、中文、ID 或序号"><select id=m aria-label="模块"><option value="">全部模块</option></select><select id=s aria-label="处理状态"><option value="">全部状态</option><option>改译</option><option>保留</option><option>存疑</option><option>未审校</option><option>暂无法处理</option></select><button id=prev>上一页</button><button id=next>下一页</button><output id=count></output></nav><div id=list></div></main>
<script>const rows=__JSON__,el=id=>document.getElementById(id),m=el('m'),s=el('s'),q=el('q');
for(const name of [...new Set(rows.map(r=>r.module||'中文额外分支'))].sort())m.add(new Option(name,name));
let pos=0,subset=rows;
function draw(){const list=el('list');list.replaceChildren();el('count').textContent=(subset.length?pos+1:0)+'–'+Math.min(subset.length,pos+40)+' / '+subset.length;el('prev').disabled=!pos;el('next').disabled=pos+40>=subset.length;
for(const r of subset.slice(pos,pos+40)){const b=document.createElement('article');list.append(b);function add(tag,str,parent=b){const t=document.createElement(tag);t.textContent=str;parent.append(t);return t}
add('b','#'+r.n+'　'+r.k);add('small',[r.state,r.review,r.batch,r.source?r.source+' L'+r.line:'中文额外分支','chi/strings.yml L'+r.chi_line].join('　·　'));const box=add('section','');for(const [title,v] of [['英文原文',r.en],['官方中文',r.zh],['精校候选',r.text]]){const t=add('p','',box);add('strong',title,t);t.append(v??'—')}add('small',r.note+(r.soft_wrap?'　·　按语义边界辅助断行':'')+(r.format_flags?'　·　需核查格式':''))}}
function search(){let v=q.value.trim().toLowerCase();subset=rows.filter(r=>(!m.value||m.value===(r.module||'中文额外分支'))&&(!s.value||s.value===r.state)&&(!v||String(r.n)===v||[r.k,r.en,r.zh,r.text].some(x=>x&&x.toLowerCase().includes(v))));pos=0;draw()}
q.oninput=m.onchange=s.onchange=search;el('prev').onclick=()=>{pos-=40;draw();scrollTo(0,0)};el('next').onclick=()=>{pos+=40;draw();scrollTo(0,0)};draw()</script></html>"""
html=html.replace('__PROGRESS__',f"已初审 {s['covered']:,} / {s['total']:,}　·　未审 {s['unread']:,}　·　存疑 {s['states']['存疑']:,}　·　有复核记录 {s['reviewed']:,}").replace('__JSON__',json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
assert json.loads(html.split('const rows=',1)[1].split(',el=id=>',1)[0])==rows
(W/'index.html').write_text(html,'utf8')
print('HTML roundtrip OK',len(rows))
