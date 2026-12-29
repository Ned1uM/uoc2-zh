"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {performance} = require("node:perf_hooks");
const vm = require("node:vm");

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
    throw new Error("Viewer must render data as text or explicitly constructed nodes");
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

function boot(html) {
  const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)];
  assert.equal(scripts.length, 2);
  const elements = new Map([...html.matchAll(/<([a-z-]+)\b[^>]*\bid="([\w-]+)"/g)]
    .map(match => [match[2], new Element(match[1])]));
  elements.get("e1-data").textContent = scripts[0][1];
  const errors = [];
  const context = vm.createContext({
    document: {getElementById: id => elements.get(id), createElement: tag => new Element(tag), querySelectorAll: () => []},
    window: {matchMedia: () => ({matches: false})},
    console: {error: error => errors.push(error)}, setTimeout, clearTimeout,
  });
  const time = performance.now();
  new vm.Script(scripts[1][1], {filename: "viewer-inline.js"}).runInContext(context, {timeout: 10000});
  assert.equal(errors.length, 0, errors.map(String).join("\n"));
  return {elements, context, elapsed: performance.now() - time};
}

function* descendants(elem) {
  yield elem;
  for (const child of elem.children) yield* descendants(child);
}

const template = readFileSync(join(__dirname, "index.template.html"), "utf8");
assert.equal(template.split("/*E1_DATA*/").length, 2, "one data placeholder");
assert.doesNotMatch(template, /\b(?:fetch|XMLHttpRequest|innerHTML|eval)\s*[.(=]/);

const hostile = '<img src=x onerror="alert(1)"> </ScRiPt> <script>throw Error("injected")</script>';
const id = "briefing#situation";
const fixture = {
  rows: [
    {n: 7895, key: "story", branch: "one", text: "冬季风暴\n形势说明 " + hostile, line: 53, module: "战役",
      kind: "英中", en: "Winter Storm context", official: "形势", state: "已定位", reason: "", params: "{0}"},
    {n: 7896, key: "story", branch: "other", text: "本键其他分支", line: 54, module: "战役", kind: "英中", state: "已定位"},
    {n: null, key: "extra", branch: "", text: "折行候选", line: 55, module: "补缺", kind: "补缺", state: "候选"},
    {n: 61, key: "only", branch: "", text: "只有引用", line: 56, module: "编辑器", kind: "英中", state: "仅引用"},
    ...Array.from({length: 45}, (_, i) => ({n: 100 + i, key: `absent_${i}`, branch: "", text: "暂无定位",
      line: 57 + i, module: "教程", kind: "英中", state: "未定位"})),
  ],
  controls: {
    [id]: {family: "LiberationSerif", weight: "normal", size: 14, px: 21, width: 666, wrap: "native_multiline",
      natural_wrap_width: 666, available_width: null, font_file: "NotoSerifCJKsc-Regular.otf",
      source: ["config/ui/yml/briefing.yml:30"], layout_width: {value: 700, note: "设计参考"},
      reference_rects: {100: [0, 0, 466, 20], 200: [0, 0, 931, 40]},
      note: hostile, enhanced: {px: 18, font_file: "Sample.ttf", version: "增强 v1.1.0"},
      scales: {100: {px: 14, width: 444, scale_applied: 100}, 200: {px: 28, width: 888, scale_applied: 200}}},
  },
  bindings: {story: [[id, "base/data/briefing.yml:39", "独立剧本时显示", "确认"]],
    extra: [[id, "lib/briefing.pyc:31", "候选转换", "候选"]]},
  refs: {files: ["base/data/snow/event.yml"], hits: {story: [[0, 234, "code trace"]], only: [[0, 235]]},
    manual: {only: "经人工定位的代码分支"}},
  summary: {},
};

const mockHtml = template.replace("/*E1_DATA*/", () => JSON.stringify(fixture).replaceAll("<", "\\u003c"));
const {elements} = boot(mockHtml);
const get = id => elements.get(id);
function search(term, module = "", evidence = "") {
  get("query").value = term;
  get("module").value = module;
  get("evidence").value = evidence;
  get("module").emit("change");
}

assert.equal(get("total-rows").textContent, "49");
assert.equal(get("results").children.length, 36);
get("next").emit("click");
assert.equal(get("results").children.length, 13);
assert.equal(get("page").textContent, "第 2 / 2 页");
get("previous").emit("click");
search("＃７８９５");
assert.equal(get("results").children.length, 1);
assert.match(get("detail").textContent, /冬季风暴\n形势说明/);
assert(get("detail").textContent.includes(hostile));
assert(![...descendants(get("detail"))].some(elem => elem.tagName === "img" || elem.tagName === "script"));
for (const phrase of ["英文原文", "官方简中", "666 px", "初排宽", "18 px", "增强 v1.1.0", "声明宽", "可用宽", "931 px",
  "UI 100% 与 200%", "独立剧本时显示", "base/data/snow/event.yml:234", "NotoSerifCJKsc-Regular.otf", "{0}"]) {
  assert(get("detail").textContent.includes(phrase), phrase);
}
const branch = [...descendants(get("detail"))].find(elem => elem.tagName === "button" && elem.textContent === "other");
branch.emit("click");
assert(get("detail").textContent.includes("本键其他分支"));
const share = [...descendants(get("detail"))].find(elem => elem.tagName === "button" && elem.textContent.startsWith("查看共用此控件"));
share.emit("click");
assert.equal(get("results").children.length, 3);
search("winter context");
assert.equal(get("results").children.length, 1);
search("冬季风暴 event.yml:234");
assert.equal(get("results").children.length, 1);
search("base\\data/snow/event.yml", "编辑器", "仅引用");
assert.equal(get("count").textContent, "1 个分支");
assert.match(get("detail").textContent, /#61/);
assert.match(get("detail").textContent, /经人工定位的代码分支/);
search(id, "补缺", "候选");
assert.equal(get("count").textContent, "1 个分支");
assert.match(get("detail").textContent, /折行候选/);
search("确实没有结果");
assert.match(get("detail").textContent, /没有符合条件/);
get("reset").emit("click");
assert.equal(get("results").children.length, 36);
console.log("Viewer smoke passed: search, pagination, branches, peer controls, widths, literal rendering.");

if (process.argv[2]) {
  const output = readFileSync(process.argv[2], "utf8");
  const {elements: actual, elapsed} = boot(output);
  assert.equal(actual.get("total-rows").textContent, "16,851");
  assert.equal(actual.get("total-keys").textContent, "16,796");
  actual.get("query").value = "7895";
  actual.get("module").emit("change");
  assert.equal(actual.get("count").textContent, "1 个分支");
  assert.match(actual.get("detail").textContent, /#7895/);
  assert.match(actual.get("detail").textContent, /666 px/);
  assert.match(actual.get("detail").textContent, /414 px/);
  for (const [term, checks] of [["13556", [/14\/22/, /Buffs/, /UoC2D1Serif7/]],
                                ["5947", [/D2 历史样例/, /267 px/, /255 px/]],
                                ["4190", [/仅引用/]], ["4197", [/hq_sheet#hq_name/, /228 px/]]]) {
    actual.get("query").value = term;
    actual.get("module").emit("change");
    for (const pattern of checks) assert.match(actual.get("detail").textContent, pattern);
  }
  console.log(`Generated viewer booted in ${Math.round(elapsed)} ms in the Node DOM model.`);
}
