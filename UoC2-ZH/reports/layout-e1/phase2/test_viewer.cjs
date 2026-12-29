"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {performance} = require("node:perf_hooks");
const vm = require("node:vm");
const {gzipSync, gunzipSync} = require("node:zlib");

class Element {
  constructor(tagName) {
    this.tagName = tagName;
    this.children = [];
    this.dataset = {};
    this.attributes = {};
    this.listeners = {};
    this.value = "";
    this.text = "";
  }
  get textContent() {
    return this.text + this.children.map(child => child.textContent).join("");
  }
  set textContent(text) {
    this.text = String(text);
    this.children = [];
  }
  set innerHTML(_) {
    throw new Error("Viewer must render evidence as literal text");
  }
  append(...children) {
    this.children.push(...children);
  }
  replaceChildren(...children) {
    this.children = children;
    this.text = "";
  }
  insertBefore(child, reference) {
    const index = this.children.indexOf(reference);
    assert(index >= 0);
    this.children.splice(index, 0, child);
  }
  setAttribute(name, value) {
    this.attributes[name] = value;
  }
  addEventListener(type, fn) {
    this.listeners[type] = fn;
  }
  emit(type) {
    if (!this.disabled) this.listeners[type]?.();
  }
  focus() {}
  scrollIntoView() {}
}

function* walk(node) {
  yield node;
  for (const child of node.children) yield* walk(child);
}

async function boot(html) {
  const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
  assert.equal(scripts.length, 1);
  const elements = new Map([...html.matchAll(/<([a-z-]+)\b[^>]*\bid="([\w-]+)"/g)]
    .map(match => [match[2], new Element(match[1])]));
  const buttons = [...html.matchAll(/<button\b[^>]*\bdata-(scale|profile|query)="([^"]+)"/g)].map(([, kind, value]) => {
    const b = new Element("button"); b.dataset[kind] = value; return b;
  });
  const errors = [];
  const context = vm.createContext({
    document: {getElementById: id => elements.get(id), createElement: tag => new Element(tag),
      querySelectorAll: selector => buttons.filter(b => Object.hasOwn(b.dataset, selector.slice(6, -1)))},
    window: {matchMedia: () => ({matches: false})}, console: {error: error => errors.push(error)},
    setTimeout, clearTimeout, Blob, Response, DecompressionStream, atob,
  });
  const start = performance.now();
  new vm.Script(scripts[0][1], {filename: "phase2-viewer-inline.js"}).runInContext(context, {timeout: 10000});
  await vm.runInContext("viewerBoot", context);
  assert.equal(errors.length, 0, errors.map(String).join("\n"));
  const get = id => elements.get(id);
  return {get, elapsed: performance.now() - start, context,
    select: (group, value) => {
      const selected = buttons.find(b => b.dataset[group] === String(value));
      assert(selected, `${group}/${value}`);
      selected.emit("click");
      if (group !== "query") assert.equal(selected.attributes["aria-pressed"], "true");
    }, search: (value, mode = "") => {
      get("query").value = value;
      get("mode").value = mode;
      get("mode").emit("change");
    }};
}

const template = readFileSync(join(__dirname, "viewer.template.html"), "utf8");
assert.equal(template.split("/*P2_DATA*/").length, 2);
assert.match(template, /const packed=\/\*P2_DATA\*\/;/);
assert.doesNotMatch(template, /\b(?:fetch|XMLHttpRequest|innerHTML|eval)\s*[.(=]/);
const hostile = '<img src=x onerror="alert(1)"> </ScRiPt> <script>throw Error("injected")</script>';
const cid = "tooltip_enroute_hq#text_range";
const notify = "message#text_content";
const pair = {scale: 150, control: cid, source: "base/config/ui/yml/tooltip_enroute_hq.yml:6"};
const data = {
  keys: {
    id_range_trucks: {text: "指挥范围{0}MP（{1}辆卡车）", n: [12, 13], controls: [cid], module: "tooltip"},
    idp_n_turns: {text: "{0} 个回合", n: [33], controls: [cid], module: "ui"},
    id_notification: {text: "开放式通知", n: [24], controls: [notify], module: "ui"},
    id_zone_first: {text: "战区次数", n: [8849], controls: [cid], module: "ui"},
    id_zone_second: {text: "部署原因", n: [8850], controls: [cid], module: "ui"},
    ...Object.fromEntries(Array.from({length: 36}, (_, i) => ["other_" + i, {text: "更多样本", n: [600 + i], controls: [], module: "ui"}])),
  },
  controls: {[cid]: {px: 21, font_file: "assets/fonts/NotoSerifCJKsc-Regular.otf", width_basis: "多行初排"}, [notify]: {px: 21}},
  cases: [
    {id: 1, key: "id_range_trucks", state: "整数输入", evidence: "resource", source: "base/sample.yml:8",
      args: [10, 3], types: ["int", "int"], translations: {
        en: {result: "Range 10 MP", branch: "", status: "unused"},
        official: {result: "范围 10 MP", branch: "", status: "ok"},
        text: {result: "指挥范围10MP（3辆卡车）" + hostile, branch: "default", status: "ok"},
      }},
    {id: 2, key: "id_range_trucks", state: "未获真实输入", source: "fixture", evidence: "unresolved", args: null, types: [], translations: {}},
    {id: 3, key: "idp_n_turns", state: "仅验证类型", source: "fixture", evidence: "probe", args: ["1"], types: ["str"],
      translations: {en: {result: null, branch: null, status: "missing"},
        official: {result: null, branch: null, status: "missing_inner", missing: ["id_inner"]},
        text: {result: "正好一次", branch: "1", status: "ok"}}},
  ],
  spans: [{id: 1, control: cid, scale: 150, px: 21, base: [245], enhanced: [234]},
    {id: 1, control: cid, scale: 200, px: 28, base: [322], enhanced: [321]}],
  layouts: [
    {...pair, group: "windows", key: "id_range_trucks", enhanced: false, state: "范围基础实例", evidence: "replay",
      width: 255, row_width: 300, reserved: 45, icon_px: 24, lines: ["指挥范围10MP（3辆卡车", "）"], line_widths: [235, 21]},
    {...pair, group: "windows", key: "id_range_trucks", enhanced: true, state: "增强仅估算实例", evidence: "model", width: 240},
    {...pair, group: "windows", key: "id_range_trucks", scale: 200, enhanced: false, state: "基础辅助档专属", evidence: "replay", width: 340},
    {...pair, group: "windows", state: "通用在途模板", evidence: "model", width: null, non_overlap_width: 222, sample_key: "id_other"},
    {...pair, group: "windows", key: "idp_n_turns", enhanced: true, state: "其他键专属", evidence: "replay", width: 333},
    {control: notify, scale: 150, key: "id_notification", state: "通知伸展实例", evidence: "replay", width: null,
      row_width: 380, run_px: 312, allocated: 312, behavior: "intrinsic", group: "notifications"},
    {...pair, group: "combined", keys: ["id_zone_first", "id_zone_second"], state: "战区次数组合", evidence: "replay",
      width: 300, sample: "战区最多使用 2 次。允许部署。", assembled: {en: "Up to 2 uses. Deploy allowed.", official: "可使用两次。允许部署。"}},
  ],
  summary: {},
};

async function suite() {
  const payload = gzipSync(JSON.stringify(data)).toString("base64");
  const fixture = template.replace("/*P2_DATA*/", JSON.stringify(payload));
  const {get, search, select} = await boot(fixture);
  assert.equal(get("key-total").textContent, "41");
  assert.equal(get("results").children.length, 28);
  get("next").emit("click");
  assert.match(get("page").textContent, /第 2 \/ 2 页/);
  search("＃１２");
  assert.equal(get("results").children.length, 1);
  const current = () => get("detail").textContent;
  for (const text of ["范围基础实例", "255 px", "45 px", "通用在途模板", "实际分行", "已展开", "整数 · int", "已展开",
    "存在未使用的实参", "官方简中", "245 px", "折行前文字进位宽"]) assert(current().includes(text), text);
  assert(current().includes(hostile));
  assert(![...walk(get("detail"))].some(node => node.tagName === "script" || node.tagName === "img"));
  assert(!current().includes("增强仅估算实例") && !current().includes("其他键专属"));
  select("profile", "enhanced");
  assert(current().includes("估算净宽 240 px"));
  assert(current().includes("234 px"));
  assert(!current().includes("范围基础实例") && !current().includes("其他键专属"));
  select("scale", 200);
  assert(current().includes("当前组合暂无本轮此类证据"));
  assert(current().includes("321 px"));
  select("profile", "base");
  assert(current().includes("基础辅助档专属"));
  assert(current().includes("340 px"));
  select("scale", 150);
  const cases = [...walk(get("detail"))].filter(e => e.className === "case");
  cases[1].open = true;
  cases[1].emit("toggle");
  assert(current().includes("实际参数尚未核定"));
  search("idp_n_turns");
  assert(current().includes('"1"'));
  assert(current().includes("字符串 · str"));
  assert(current().includes("缺内层词条"));
  assert(current().includes("类型探针"));
  assert(!current().includes("范围基础实例"));
  search("开放式通知");
  assert(current().includes("按内容伸展") && current().includes("312 px"));
  assert(!current().includes("通过"));
  for (const n of ["8849", "8850"]) {
    search(n);
    assert(current().includes("战区次数组合"));
    assert(current().includes("组合专属记录"));
    assert(current().includes("Up to 2 uses. Deploy allowed."));
    assert(current().includes("可使用两次。允许部署。"));
    assert(current().includes("战区最多使用 2 次。允许部署。"));
  }
  search(cid, "control");
  assert.equal(get("results").children.length, 1);
  assert(current().includes("控件详情"));
  assert(current().includes("第一阶段 · 样式参考"));
  search("范围10MP");
  assert(current().includes("指挥范围"));
  console.log("Phase 2 viewer passed: gzip offline boot, design combinations, evidence scopes, composed keys, argument types and literal rendering.");
}

async function verifyArtifact(path) {
  const raw = readFileSync(path);
  const html = raw[0] === 0x1f && raw[1] === 0x8b
    ? template.replace("/*P2_DATA*/", JSON.stringify(raw.toString("base64"))) : raw.toString("utf8");
  const payload = html.match(/const packed=("[A-Za-z0-9+/=]+");/);
  assert(payload, "embedded gzip data missing");
  const dataset = JSON.parse(gunzipSync(Buffer.from(JSON.parse(payload[1]), "base64")));
  const {get, search, elapsed} = await boot(html);
  assert.equal(get("key-total").textContent, Object.keys(dataset.keys).length.toLocaleString("zh-CN"));
  assert(get("results").children.length <= 28);
  const combined = dataset.layouts.find(r => r.group === "combined" && Number(r.scale) === 150 && r.keys?.length && r.enhanced !== true);
  if (combined) {
    for (const key of combined.keys.slice(0, 2)) {
      search(key, "key");
      assert.match(get("detail").textContent, /组合文字证据/);
    }
  }
  const exampleKey = Object.keys(dataset.keys).find(key => dataset.keys[key].n?.includes(8849));
  if (exampleKey) {
    search("8849");
    const text = get("detail").textContent;
    assert.match(text, /组合文字证据/);
    assert.match(text, /本关还可使用/);
    assert.match(text, /uses left in scenario/);
  }
  console.log(`Generated Phase 2 viewer booted in ${Math.round(elapsed)} ms in the Node DOM model.`);
}

suite().then(() => process.argv[2] && verifyArtifact(process.argv[2])).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
