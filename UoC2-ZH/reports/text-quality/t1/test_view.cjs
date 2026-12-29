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
  assert.equal(count(),totals[b.value]??2905)
}
assert.equal(top.children[0].disabled,true)
top.children[1].onclick()
assert.equal(run('page'),1)
bottom.children[0].onclick()
assert.equal(run('page'),0)
quick.children.find(b=>b.textContent.includes('两处英文错误')).onclick()
assert.equal(count(),4)
assert.ok(cards.children.every(c=>c.dataset.held==='true'))
assert.match(cards.words,/只有一个空格/)
assert.ok(run('selectRows().every(r=>r.text&&r.followup==="确认订正，待集中合并")'))
for(const term of ['#8344','id_super_tooltip_sheet_items_att_loss_details','8714']) {
  query.value=term;query.oninput()
  assert.equal(count(),1)
}
query.value='No Retreat';query.oninput()
assert.ok(count()>0)
query.value='坚守阵地';query.oninput()
assert.ok(count()>=7)
query.value='__definitely_missing__';query.oninput()
assert.equal(count(),0)
clear.onclick()
area.value='tutorial';area.onchange()
level.value='P1';level.onchange()
assert.ok(count()>0&&run('selectRows().every(r=>r.module==="tutorial"&&r.priority==="P1")'))
clear.onclick()
assert.equal(count(),totals['建议修改'])
console.log('2905 rows · filters, issue links, draft separation, reset and paging verified')
