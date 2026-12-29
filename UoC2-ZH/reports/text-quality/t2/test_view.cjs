// Offline interaction checks for review.html. No browser, network, or external modules.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const assert = require('node:assert/strict')

class Element {
  constructor() { this.children=[]; this.value=''; this.dataset={}; this.textContent='' }
  append(...items) { this.children.push(...items) }
  replaceChildren(...items) { this.children=items }
  setAttribute(k,v) { this[k]=v }
  scrollIntoView() {}
  get words() { return [this.textContent,...this.children.map(c=>c.words)].join(' ') }
}
const load = name => fs.readFileSync(path.join(__dirname,name),'utf8')
const html = load('review.html')
const totals = JSON.parse(load('summary.json')).totals
const elements = {}
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) elements[id]=new Element()
elements.dataset.textContent = html.match(/<script id="dataset" type="application\/json">(.+?)<\/script>/s)[1]
const context=vm.createContext({document:{getElementById:id=>elements[id],createElement:()=>new Element()},
                               location:{hash:''}})
const run = code=>vm.runInContext(code,context,{timeout:5000})
run(html.match(/<script>([\s\S]+?)<\/script>/)[1])
const count = ()=>run('selectRows().length')
const {tabs,query,cards,quick,top,bottom,clear,area,level}=elements
assert.equal(count(),totals['建议修改'])
assert.equal(cards.children.length,20)
for(const b of tabs.children) {
  b.onclick()
  assert.equal(count(),totals[b.value]??8664)
}
assert.equal(top.children[0].disabled,true)
top.children[1].onclick()
assert.equal(run('page'),1)
bottom.children[0].onclick()
assert.equal(run('page'),0)
quick.children.find(b=>b.textContent.includes("150%")).onclick()
assert.equal(count(),6)
assert.ok(cards.children.every(c=>c.dataset.held==="true"))
assert.match(cards.words,/边框净距/)
quick.children.find(b=>b.textContent==="T部队").onclick()
assert.equal(count(),3)
assert.ok(run('selectRows().every(r=>r.text.startsWith("T部队"))'))
for(const term of ['#15805','id_unit_name_brief_NO_Dnipro','4762']) {
  query.value=term;query.oninput()
  assert.equal(count(),1)
}
query.value='carpathian_campaign';query.oninput()
assert.ok(count()>=2)
query.value='步兵团';query.oninput()
assert.ok(count()>=108)
query.value='__definitely_missing__';query.oninput()
assert.equal(count(),0)
clear.onclick()
area.value='entities';area.onchange()
level.value='P2';level.onchange()
assert.ok(count()>0&&run('selectRows().every(r=>r.module==="entities"&&r.priority==="P2")'))
clear.onclick()
assert.equal(count(),totals['建议修改'])
console.log('8664 rows · filters, issue links, draft separation, reset and paging verified')
