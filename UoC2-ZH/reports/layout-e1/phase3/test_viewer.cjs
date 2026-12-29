"use strict";
// 仅在 Node 中运行内联脚本，模拟事件与离线解包，不启动浏览器。
const assert=require("node:assert/strict");
const {readFileSync}=require("node:fs");
const {join}=require("node:path");
const {performance}=require("node:perf_hooks");
const vm=require("node:vm");
const {gzipSync,gunzipSync}=require("node:zlib");

class Element {
  constructor(tag) {
    this.tagName=tag;
    this.children=[];
    this.dataset={};
    this.attributes={};
    this.listeners={};
    this.text=this.value="";
    this.hidden=this.open=this.disabled=false;
  }
  get textContent() { return this.text+this.children.map(x=>x.textContent).join(""); }
  set textContent(v) { this.text=String(v); this.children=[]; }
  set innerHTML(_) { throw new Error("Evidence must be rendered literally"); }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children=nodes; this.text=""; }
  setAttribute(k,v) { this.attributes[k]=String(v); }
  addEventListener(type,fn) { this.listeners[type]=fn; }
  emit(type) { if (!this.disabled) this.listeners[type]?.(); }
  focus() {}
  scrollIntoView() {}
}

function* walk(element) {
  yield element;
  for (const child of element.children) yield* walk(child);
}
const find=(root,predicate)=>[...walk(root)].find(predicate);
function click(root,title) {
  const button=find(root,x=>x.tagName==="button" && x.textContent===title);
  assert(button,title); button.emit("click");
}
function expand(root,title) {
  const node=find(root,x=>x.tagName==="details" && x.children[0].textContent.startsWith(title));
  assert(node,"Missing summary: "+title); node.open=true; node.emit("toggle");
  return node;
}
const template=readFileSync(join(__dirname,"viewer.template.html"),"utf8");
assert.equal(template.split("/*P3_DATA*/").length,2);
assert.match(template,/const packed=\/\*P3_DATA\*\/;/);
assert.doesNotMatch(template,/\b(?:fetch|XMLHttpRequest|innerHTML|eval|localStorage)\s*[.(=]/);
assert.match(template,/connect-src 'none'/);
const encoded=obj=>gzipSync(JSON.stringify(obj)).toString("base64");
const fill=data=>template.replace("/*P3_DATA*/",JSON.stringify(data));

async function boot(html) {
  const start=performance.now(), top=html.indexOf("<script>"), end=html.indexOf("</script>");
  assert(top>=0 && end>top);
  assert.equal(html.lastIndexOf("<script>"),top);
  const markup=html.slice(0,top);
  const elements=new Map([...markup.matchAll(/<([a-z0-9-]+)\b[^>]*\bid="([\w-]+)"/g)]
    .map(match=>[match[2],new Element(match[1])]));
  const presets=[...markup.matchAll(/<button\b[^>]*\bdata-(scale|query)="([^"]+)"/g)]
    .map(([,key,val])=>{ const b=new Element("button"); b.dataset[key]=val; return b; });
  const errors=[], reads=[];
  const context=vm.createContext({
    document:{createElement:tag=>new Element(tag),getElementById:key=>elements.get(key),
      querySelectorAll:sel=>presets.filter(b=>Object.hasOwn(b.dataset,sel.slice(6,-1)))},
    console:{error:e=>errors.push(String(e))}, window:{matchMedia:()=>({matches:false})},
    setTimeout,clearTimeout,Blob,Response,DecompressionStream,
    atob:input=>{ reads.push(input.length); return atob(input); },
  });
  new vm.Script(html.slice(top+8,end),{filename:"phase3-viewer-inline.js"}).runInContext(context,{timeout:20000});
  const run=code=>vm.runInContext(code,context);
  await run("viewerBoot");
  const ready=()=>run("viewerActivity");
  const get=id=>elements.get(id);
  function search(q,flag="") {
    get("query").value=q; get("flag").value=flag; get("flag").emit("change"); return ready();
  }
  function select(type,value) {
    const b=presets.find(x=>x.dataset[type]===String(value));
    assert(b,type+"/"+value); b.emit("click");
    if (type==="scale") assert.equal(b.attributes["aria-pressed"],"true");
    return ready();
  }
  return {get,run,ready,search,select,errors,reads,elapsed:performance.now()-start,
          detail:()=>get("detail").textContent};
}

const hostile='<img src=x onerror="alert(1)"> </ScRiPt> <script>throw Error("injected")</script>';
const k="id_example", peer="id_peer", cid="sheet:score#objective_font", other="window#name";
function item(id,scale=150,flag="精校新增",change="增强仍有风险") {
  return {id,key:k,path:k,control:cid,state:"状态"+id,source:"源文件"+id,evidence:"replay",
    args:[1,2],detail:"条件"+id,origin:flag,change,scale,
    metrics:{
      en:{text:"Enemy units",used:30,limit:55,gap:25,issue:"未见异常"},
      official:{text:"官方名",used:40,limit:45,gap:5,issue:"未见异常"},
      base:{text:hostile,used:114,limit:-9,gap:-123,issue:"超宽",side:"期限",lines:["第一行","第二行"]},
      enhanced:{text:"增强全文",used:74,limit:72,gap:-2,issue:"截行",lines:["增强一","增强二"]},
    }};
}
function fixture() {
  const records=[item(0),item(1,100),item(2,200),item(3),item(4),item(5),item(6),item(7),item(8),
                 item(9),item(10),item(11),item(12),item(13),item(14)];
  records[0].paths=[k,peer];
  for (const r of records.slice(3,11)) { r.key=r.path="id_many"; r.control=other; }
  records[10].control=cid;
  Object.assign(records[11],{key:"id_missing",path:"id_missing",evidence:"advance",metrics:{base:null},
    origin:"未测",change:"未测"});
  records[12].control=other;
  Object.assign(records[13],{key:"id_cond",path:"id_cond/1",evidence:"model",template_only:true});
  records[14].control=other;
  const index={controls:{[cid]:{family:"LiberationSerif"},[other]:{width:210}},summary:{},rows:[]};
  function put(key,n,text,ids,labels,extra={}) {
    index.rows.push({key,path:key,n,text,en:"English "+key,official:"原文"+key,
      state:"已定位",module:"界面",ids,controls:[cid],candidates:[],flags:{150:labels},...extra});
  }
  put("id_no",1,"尚未确定",[],["未测"],{reason:"仅有来源",state:"未定位",controls:[],candidates:["unseen#item"]});
  put(k,9341,"检索样例",[0,1,2],[],{flags:{150:["精校新增","增强仍有风险","超宽"],100:["仅上界"],200:["仅英文风险"]}});
  put(peer,5947,"组合另一键",[0],["增强新增"]);
  put("id_many",4197,"高频样例",[3,4,5,6,7,8,9,10],["增强消除"],{controls:[other,cid]});
  put("id_cond",9986,"条件示例",[13],["条件模型"],{path:"id_cond/1",branch:"1"});
  put("id_missing",7,"没有指标",[11],["仅进位"]);
  put("id_null",null,"无序号",[],["原版已有"]);
  for (let n=0;n<35;n++) put("id_empty_"+n,200+n,"分页样例",[],["未测"]);
  const blocks=[];
  for(let start=0;start<records.length;start+=2) blocks.push(encoded(records.slice(start,start+2)));
  return {index:encoded(index),size:2,blocks};
}

async function suite() {
  const input=fixture();
  const v=await boot(fill(input));
  const {get,search,select,detail,ready,run}=v;
  assert.deepEqual(v.errors,[]);
  assert.equal(get("main").attributes["aria-busy"],"false");
  assert.equal(get("total").textContent,"42");
  assert.equal(get("revision").textContent,"1");
  assert.equal(get("remaining").textContent,"2");
  assert.equal(get("results").children.length,24);
  assert.equal(v.reads.length,3,"仅解压索引及当前分支引用的两个块");
  assert(detail().includes("检索样例") && detail().includes("源文件0"));
  assert(!detail().includes("源文件1"));
  assert(detail().includes(hostile));
  assert(detail().includes("-123") && detail().includes("-9"));
  assert(detail().includes("Enemy units") && detail().includes("官方名") && detail().includes("增强全文"));
  assert(detail().includes("组合词条"));
  const evidence=expand(get("detail"),"同排占位");
  assert(evidence.textContent.includes("第一行") && evidence.textContent.includes("第二行"));
  assert(evidence.textContent.includes("期限"));
  const control=expand(get("detail"),"第一阶段控件参考");
  assert(control.textContent.includes("LiberationSerif"));
  click(get("detail"),peer); await ready();
  assert(detail().includes("组合另一键") && detail().includes("源文件0"));
  await select("query",9341);
  await select("scale",100);
  assert(detail().includes("源文件1") && !detail().includes("源文件0"));
  assert.equal(get("revision").textContent,"0");
  await select("scale",200);
  assert(detail().includes("源文件2"));
  assert.equal(v.reads.length,3,"切换比例不重复解压相同块");
  await select("scale",150);
  await search("＃９３４１"); assert(detail().includes("检索样例"));
  await search("English ID_PEER"); assert(detail().includes("组合另一键"));
  await search("原文id_example"); assert(detail().includes("检索样例"));
  await search("尚未确定");
  assert(detail().includes("仅有来源") && detail().includes("本档没有"));
  await search("unseen#item"); assert(detail().includes("候选控件"));
  await search("没有指标");
  assert(detail().includes("缺少本版本结果") && !detail().includes("NaN"));
  await search("无序号"); assert(detail().includes("无序号"));
  await search("","priority"); assert.equal(get("results").children.length,2);
  await search("","增强新增"); assert.equal(get("results").children.length,1);
  await search("","不存在"); assert.equal(get("results").children[0].className,"empty");
  assert(detail().includes("没有匹配"));
  get("reset").emit("click"); await ready();
  get("next").emit("click"); await ready();
  assert.equal(get("results").children.length,18); assert(get("next").disabled);
  get("prev").emit("click"); await ready(); assert(get("prev").disabled);
  await select("query",9986);
  assert(detail().includes("仅为模板探测") && detail().includes("条件模型"));
  await search(other);
  assert(detail().includes("7 条记录"));
  click(get("detail"),"下一组"); await ready(); assert(detail().includes("第 2 / 2 页"));
  await select("query",4197); assert(detail().includes("8 条记录"));
  const chooser=find(get("detail"),x=>x.tagName==="select");
  chooser.value=cid; chooser.emit("change");
  assert(detail().includes("源文件10") && !detail().includes("源文件3"));

  // 同一异步读的旧结果不得覆盖后来的选择。
  run('const savedUnpack=unpack; unpack=async s=>{ await new Promise(done=>setTimeout(done,20)); return savedUnpack(s); };');
  await run('unpack(packed.index).then(d=>createViewer(d,recordReader(packed)))');
  const previous=search("4197"); await search("9986"); await previous;
  assert(detail().includes("源文件13") && !detail().includes("源文件3"));
  assert.equal(get("detail").attributes["aria-busy"],"false");
  assert.deepEqual(v.errors,[]);

  // 小缓存汰换、id=0、块边界、损坏块与失败隔离。
  const calls=await run('(async()=>{let n=0; const read=recordReader({size:1,blocks:Array(10).fill(1)},async()=>{n++;return [{}]}); for(let i=0;i<10;i++)await read([i],()=>true);await read([9,0],()=>true);return n})()');
  assert.equal(calls,11);
  const broken=fixture();
  broken.blocks[0]="!invalid";
  const bad=await boot(fill(broken));
  assert.equal(bad.errors.length,1); assert(bad.detail().includes("无法读取"));
  await bad.select("query",9986); assert(bad.detail().includes("条件示例"));
  const unable=await boot(fill({...input,index:"!invalid"}));
  assert(unable.detail().includes("未能解包"));
  console.log("查看器模拟测试通过，覆盖检索、比例、标记、组合键、四版余量、分组分页、异步切换、缓存和损坏数据。");
}

async function artifact(path) {
  let raw=readFileSync(path==="-"?0:path);
  if (raw[0]===0x1f && raw[1]===0x8b) raw=gunzipSync(raw);
  let html=raw.toString("utf8").replace(/^\uFEFF/,"");
  if (html.trimStart().startsWith("{")) html=fill(JSON.parse(html));
  assert(!html.includes("/*P3_DATA*/"));
  const viewer=await boot(html);
  const {get,select,detail,errors}=viewer;
  assert.deepEqual(errors,[]);
  assert(get("results").children.length>0 && get("results").children.length<=24);
  for (const n of [9341,5947,4197,9986]) {
    await select("query",n);
    assert(detail().includes("#"+n+" ·"),"未定位 #"+n);
    for (const scale of [150,100,200]) {
      await select("scale",scale);
      assert(detail().includes(scale+"% ·") || detail().includes("本档没有"),"缺少比例说明");
      assert.equal(get("detail").attributes["aria-busy"],"false");
    }
    await select("scale",150);
  }
  assert.deepEqual(errors,[]);
  await select("query",5947);
  assert(detail().includes("精校基础") && detail().includes("精校增强"));
  assert(detail().includes("克拉斯诺格瓦尔杰伊斯克"));
  console.log("成品离线模拟通过，索引 "+get("total").textContent+" 个分支，初次解包和呈现 "+Math.round(viewer.elapsed)+" ms。");
}

suite().then(()=>process.argv[2] && artifact(process.argv[2])).catch(error=>{
  console.error(error);
  process.exitCode=1;
});
