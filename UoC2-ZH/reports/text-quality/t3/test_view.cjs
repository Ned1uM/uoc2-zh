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
totals['建议修改']+=6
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
  assert.equal(count(),totals[b.value]??3996)
}
assert.equal(top.children[0].disabled,true)
top.children[1].onclick()
assert.equal(run('page'),1)
bottom.children[0].onclick()
assert.equal(run('page'),0)
function select(mark){quick.children.find(b=>b.textContent===mark).onclick()}
select('但泽')
assert.equal(count(),3)
assert.equal(run('selectRows().filter(r=>r.text==="但泽").length'),2)
select('D1 风险')
assert.equal(count(),2)
assert.match(cards.words,/边框净距 6/)
select('日期有差异')
assert.equal(count(),11)
assert.ok(cards.children.every(c=>c.dataset.held==="true"))
select('六处联动')
assert.equal(count(),6)
assert.ok(run('selectRows().every(r=>r.module==="linked")'))
for(const term of ['#15655','id_cities_label_Danzig','7319']) {
  query.value=term;query.oninput()
  assert.equal(count(),1)
}
query.value='__definitely_missing__';query.oninput()
assert.equal(count(),0)
clear.onclick()
area.value='objectives';area.onchange()
level.value='P2';level.onchange()
assert.equal(count(),16)
clear.onclick()
assert.equal(count(),61)
console.log('3990 T3 + 6 linked records. Filters, dates, paging, drafts and D1 checked.')
