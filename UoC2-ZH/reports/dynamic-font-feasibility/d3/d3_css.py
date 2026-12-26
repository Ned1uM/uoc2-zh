"""Build 25892462 的司令部详情 CSS 离线重放，须用 Python 3.14。

原生 Builder._load_css 按语言选择流，游戏随附的 tinycss 和 tools/css 负责
解析、匹配、级联与缩放。使用固定指纹的原版数据，在内存中构造节点，
不导入游戏包，不访问用户配置，不执行控件、绘制或布局。文件查找、YAML
读取和控件构造均为离线适配，不能据此认定实际装载、字形或可见性。
"""
from __future__ import annotations

import __future__
import binascii
import builtins
import collections
import functools
from hashlib import sha256
import importlib.util
from io import BytesIO
import itertools
import marshal
import operator
from pathlib import Path
import re
import string
import sys
from types import CodeType, FunctionType, SimpleNamespace as NS

_VENDOR = Path(__file__).resolve().parents[4] / "UoC2-phase1/vendor"
sys.path.insert(0, str(_VENDOR))
try:
    import yaml
finally:
    sys.path.pop(0)


# 所有输入均先校验，再反序列化。仅执行下列 CSS 解析模块和指定的 Builder 方法。
_INPUTS = {
    "lib/engine/ui/builder.pyc": "823bed5129dd4ba3984d4d343b7f5b2a1a2257cbdb2a4ebe40e854dc2b90cca8",
    "lib/tools/css/css.pyc": "273cd997e186cb9a4b87121f78c7f246983902cc52461f673ff13cb6724d9cbd",
    "lib/tools/css/css_node.pyc": "86e98343690ee4db19f97e2f690e44cbc2bca5cda7abc8e4b72bb8ee466a405d",
    "lib/tools/css/css_parse_properties.pyc": "a7b2a41295963218a2370557ab7f155d5e263faae7aa5033a833a094ad106bbf",
    "lib/tools/css/css_properties.pyc": "c4b1eea2902c782cf9f333378fa0168d615fbf63ef2ea53b7d740a76489c61b6",
    "lib/tools/css/css_parsers.pyc": "d73cac4f9720e577e55a6e47addaa196211319d6bc2d20ce6a1df129f226ed1c",
    "lib/tools/css/selectors.pyc": "28e250c6936c0c8b4ba7aadaa0ec88fbe8ec8b050edea154579f7b86b76d77ba",
    "lib/tinycss/__init__.pyc": "84b7c412c134564a5acd422ba2153ec75cd22b909843a30bf31eefd49dee6e0f",
    "lib/tinycss/color3.pyc": "21cf89a56bc87859e1123d7fbf37340b0aa8768b095aee2ec67bf024fc6d69f5",
    "lib/tinycss/css21.pyc": "b9537943d33c5c814d5210c882e35a34509d1b3e5fc6248449fe62e2fdc32f90",
    "lib/tinycss/decoding.pyc": "f85a8d2fa59d4f42df186e5f263af7ba4d7fa4ee879d2c5e3e165b5a443aa6cd",
    "lib/tinycss/fonts3.pyc": "d054cc233e8a1da6de0c2287019eb23be05fb6e544be9d34ba3120a73da1dd74",
    "lib/tinycss/page3.pyc": "4bd03a36b80300b8aa2ae6b892b25567671598199f77035f75d72e2aedef4af5",
    "lib/tinycss/parsing.pyc": "25c57dbfce32958d5d5f43267f2312dd3cc58f11c8ba3bd61d5676a2e213e5dc",
    "lib/tinycss/token_data.pyc": "5cf9671d2144e6a45019bfe444b5dc2b33c4967e7838e7deb1602676da688660",
    "lib/tinycss/tokenizer.pyc": "144f4e85978281696c61c26325aa50c7c9c31e521a5279c1f81a1307de7f56b4",
    "lib/tinycss/version.pyc": "68bac4d6876488145c9add3ff605b6a93a8139e5872a35d209b4fe1d7e915e4e",
    "_packages/base/config/ui/css/shared.css": "f0704575f458ec4264f59cca48618cac1432fee5bd70b2a01372fd58a1b82dbb",
    "_packages/base/config/ui/css/hq_sheet.css": "7dee29b45a56109b2d4c63ffb344cfc2f24bce78565b2272cdd41ea1f2bb836f",
    "_packages/base/config/ui/yml/hq_sheet.yml": "5438d335e25409041041ce2b2c55d873343d5c72b39b6805250bb780dc9a5e62",
    "_packages/base/config/ui/yml/stub_shorthands.yml": "094893326500f2bb11e2a5ff6dd5517b79943ffc02c8bc2cf29b755c779ce691",
    "_packages/base/config/ui/yml/stub_defaults.yml": "cf0f20cf97cbbd799c15b0e0a2822b3c3af45bad0fe5ec687bc941ee76dbf746",
    "_packages/base/config/ui_scaling.yml": "d3e24413f68337bf2f4978fd95d0cd924dcf0777002408531005bdc6b671e21e",
    "_packages/base/config/game.yml": "acbb649e7153dddb2510e8b2a329c3bac76463d636e29d1dcfcab18a77ee6e72"
}
_CONFIG = "_packages/base/config/"
_CSS = _CONFIG + "ui/css/"
_OVERRIDE = "hq_sheet_chi.css"
# 与 D2 的六种语言参数一致。jpn、kor 仅用于验证分流，原版未附带两种词典。
_LANGUAGES = ("chi", "eng", "ger", "rus", "jpn", "kor")


def _read_inputs(game: Path):
    data = {}
    for name, expected in _INPUTS.items():
        raw = (game / name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"Build 25892462 输入指纹不符 {name}")
        if name.endswith(".pyc") and raw[:4] != importlib.util.MAGIC_NUMBER:
            raise ValueError("请使用 Python 3.14 重放 CSS")
        data[name] = raw
    if any((game / "_packages").glob("*/config/ui/css/hq_sheet_*.css")):
        raise ValueError("已存在司令部详情语言样式，需要重新核对覆盖顺序")
    return data


def _fail(*args, **kwargs):
    raise ValueError("原生 CSS 解析警告 " + " ".join(map(str, args)))


def _css_modules(data):
    # 不把游戏目录加入 sys.path 或 sys.modules。只向这组已核验的纯 Python
    # 代码提供必要依赖。没有 open、eval 或通用导入。不存在可选加速器。
    env = {name: getattr(builtins, name) for name in (
        "__build_class__ ImportError IndexError LookupError NameError TypeError "
        "UnicodeDecodeError ValueError all any chr classmethod dict enumerate float "
        "frozenset hasattr hex id int isinstance iter len list max min next object "
        "ord property range reversed set staticmethod str super tuple type zip"
    ).split()}
    modules = {
        "__future__": __future__, "binascii": binascii, "collections": collections,
        "functools": functools, "itertools": itertools, "operator": operator,
        "re": re, "string": string, "sys": NS(maxunicode=sys.maxunicode),
        "types": NS(SimpleNamespace=NS), "numpy": NS(),
        "tools.geom.bezier": NS(CubicBezierCurve=None),
        "logging": NS(getLogger=lambda _: NS(warning=_fail)),
    }

    def resolve(name, context, local, fromlist, level=0):
        if level == 1:
            package = context["__package__"]
            if not name:
                if package == "tinycss" and fromlist == ("token_data",):
                    return NS(token_data=load("tinycss.token_data"))
                raise ImportError(fromlist)
            name = package + "." + name
        if name in modules:
            return modules[name]
        return load(name)

    def load(name):
        if name in modules:
            return modules[name]
        path = "lib/" + name.replace(".", "/") + ("/__init__" if name == "tinycss" else "") + ".pyc"
        if path not in data or not path.startswith(("lib/tools/css/", "lib/tinycss/")):
            raise ImportError(name)
        mod = NS(__name__=name, __package__=name.rpartition(".")[0] or name, __builtins__=env)
        modules[name] = mod
        exec(marshal.loads(data[path][16:]), vars(mod))
        return mod

    env.update(__import__=resolve, print=_fail)
    return load("tools.css.css"), load("tools.css.css_properties")


def _method(builder, method, **context):
    code = next(c for c in builder.co_consts if isinstance(c, CodeType) and c.co_name == method)
    env = dict(dict=dict, str=str, id=id, list=list, getattr=getattr, setattr=setattr,
               delattr=delattr, hasattr=hasattr)
    return FunctionType(code, dict(__builtins__=env, **context))


def _size(css: bytes) -> int:
    # D3 Alpha 1 仅接受一个整数像素声明。拒绝重复、无效或恰好未命中的额外规则。
    if not isinstance(css, bytes):
        raise ValueError("请输入 CSS 原始字节")
    match = re.fullmatch(rb"\s*#hq_name\s*\{\s*font-size\s*:\s*([1-9]\d?)px\s*;\s*\}\s*", css)
    if not match or int(match[1]) >= 20:
        raise ValueError("D3 Alpha 1 只允许 #hq_name 单条 font-size 缩小声明")
    return int(match[1])


class _Replay:
    def __init__(self, game):
        self.data = data = _read_inputs(game)
        self.mod, self.props = _css_modules(data)
        self.mod.set_default_css(BytesIO(data[_CSS + "shared.css"]))
        scaling = yaml.safe_load(data[_CONFIG + "ui_scaling.yml"])
        self.mod.UI_SCALING_CONF = NS(enabled=frozenset(scaling["enabled"]))
        code = marshal.loads(data["lib/engine/ui/builder.pyc"][16:])
        self.builder = next(c for c in code.co_consts if isinstance(c, CodeType) and c.co_name == "Builder")
        self.substitute = _method(self.builder, "_substitute", SimpleNamespace=NS)
        shorthands = yaml.safe_load(data[_CONFIG + "ui/yml/stub_shorthands.yml"])
        defaults = yaml.safe_load(data[_CONFIG + "ui/yml/stub_defaults.yml"])
        self.stubs = NS(
            _widgets={"button", "tool_button", "label", "separator"}, _kwargs={},
            _stub_defaults={(d["type"], None): {k: v for k, v in d.items() if k != "type"} for d in defaults},
            _stub_shorthands={(d["type"], None): [NS(**({"stub_property": None} | s)) for s in d["shorthands"]]
                              for d in shorthands},
        )

    def _tree(self):
        # Builder._substitute 展开原版 label 的 text、img 等子节点。只构建 CSS 树。
        result = {}

        def create(d, key):
            item = NS(**({"classes": None, "children": None, "kwargs": None, "name": None} | d))
            self.substitute(self.stubs, item)
            node = self.mod.CssNode(item.type, item.name, item.type, item.classes)
            result[key] = node
            for index, child in enumerate(item.children or []):
                if isinstance(child, dict):
                    child_key = child.get("name", f"{key}/{index}")
                else:
                    child, child_key = vars(child), f"{key}/{child.name}"
                node.add_child(create(child, child_key))
            return node

        create(yaml.safe_load(self.data[_CONFIG + "ui/yml/hq_sheet.yml"]), "hq_sheet")
        return result

    def run(self, css, scale, language):
        if css is not None:
            _size(css)
        return self._cascade(css, scale, language)

    def _cascade(self, css, scale, language):
        files = {"hq_sheet.css": self.data[_CSS + "hq_sheet.css"]}
        if css is not None:
            files[_OVERRIDE] = css
        requests = []

        def lookup(name):
            requests.append(name)
            if name in files:
                stream = BytesIO(files[name])
                stream.name = name
                return stream
            return None

        load = _method(self.builder, "_load_css", ui=NS(paths=NS(ui_css_dir_abs=lookup)),
                       CSS=self.mod.CSS, get_ui_scaling_conf=self.mod.get_ui_scaling_conf)
        styles, scale_out = load("hq_sheet.css", scale, language)
        if styles.errors or self.mod._DEFAULT_CSS.errors:
            raise ValueError("游戏 CSS 解析失败")
        tree = self._tree()
        root = tree["hq_sheet"]
        root._ui_scale = scale_out or 100
        styles.apply_style(root)
        return tree, styles, requests


def nodes(game: Path, css: bytes | None, scale: int = 150, language: str = "chi") -> dict:
    """按名称返回全新的原生节点。子节点可用 hq_name/text 等键访问。"""
    return _Replay(game).run(css, scale, language)[0]


def _routes(replay, game):
    """以原版 CSS 文件名清单作输入，只重放文件选择，不创建其他窗口。"""
    stock = {p.name for p in (game / "_packages").glob("*/config/ui/css/*.css")}
    languages = {p.parent.name for p in (game / "_packages").glob("*/localization/*/strings.yml")}
    suffixes = tuple(f"_{lang}.css" for lang in _LANGUAGES)
    ordinary = sorted(n for n in stock if not n.endswith(suffixes) and n != "shared.css")
    if (languages != {"chi", "eng", "ger", "rus"}
            or not {"hq_sheet.css", "hq_selector.css", "tooltip_enroute_hq.css"} <= stock):
        raise ValueError("原版语言或司令部窗口样式清单变化")
    available = stock | {_OVERRIDE}
    route = _method(replay.builder, "_load_css", CSS=lambda *files: files,
                    ui=NS(paths=NS(ui_css_dir_abs=lambda name: name if name in available else None)),
                    get_ui_scaling_conf=replay.mod.get_ui_scaling_conf)
    hits = [(name, lang) for name in ordinary for lang in _LANGUAGES
            if _OVERRIDE in route(name, 150, lang)[0]]
    if hits != [("hq_sheet.css", "chi")]:
        raise ValueError(f"语言样式命中范围不符 {hits}")
    return len(ordinary), sorted(set(_LANGUAGES) - languages)


def _diff(before, after, properties, states):
    if before.keys() != after.keys():
        raise ValueError("节点清单变化")
    changed = {}
    for key, old in before.items():
        new = after[key]
        if old.style != new.style or old._css_states != new._css_states:
            raise ValueError(f"布局属性或状态声明变化 {key}")
        diff = sorted(prop for prop in properties
                      if any(old.get_property(prop, state) != new.get_property(prop, state) for state in states))
        if diff:
            changed[key] = diff
    return changed


def _title_sizes(tree, size, scale):
    original = {"hq_name": size, "general_name": 14, "cp_remaining": 34, "cp_total": 34}
    result = {}
    for name, px in original.items():
        label, text = tree[name], tree[name + "/text"]
        result[name] = text.get_property("font-size")
        if (result[name] != int(px * scale / 100) or label.get_property("font-size") != result[name]
                or text.parent is not label):
            raise ValueError(f"字号、继承或缩放不符 {name} {scale}%")
    return result


def probe_families(game: Path) -> dict:
    """Separate CSS-only probes. Do not mount these rules or claim the face is loaded."""
    replay = _Replay(game)
    families = ("UoC2D3Title1", "UoC2D1Serif7", "UoC2D2Obj4", "UoC2D2Bonus4", "UoC2D2Score4")
    base, _, _ = replay.run(None, 150, "chi")
    states = [None] + sorted({s for node in base.values() for s in node._css_states})
    expected = {n: ["font-family"] for n in ("hq_name", "hq_name/text")}
    results = {}
    for family in families:
        css = ("#hq_name { font-family: " + family + "; }").encode("ascii")
        tree, styles, _ = replay._cascade(css, 150, "chi")
        if (_diff(base, tree, replay.props.ALLOWED_PROPERTIES, states) != expected
                or styles.rules[-1][1] != {"font-family": family}):
            raise ValueError("Unexpected font family override")
        node = tree["hq_name/text"]
        if node.get_property("font-family") != family or node.get_property("font-weight") != "bold":
            raise ValueError("The title did not inherit the bold face")
        results[family] = dict(css_sha256=sha256(css).hexdigest(),
                               title_px=_title_sizes(tree, 20, 150)["hq_name"])
    return dict(declarations=results, changed_properties=expected, mounted=False)


def verify(game: Path, css: bytes) -> dict:
    """逐语言、逐节点对照实际级联值。输入越界、解析错误或非预期变化均中止。"""
    size = _size(css)
    replay = _Replay(game)
    route_count, without_dictionary = _routes(replay, game)
    properties = replay.props.ALLOWED_PROPERTIES
    scales, languages = {}, {}
    expected = {"hq_name": ["font-size"], "hq_name/text": ["font-size"]}
    for scale in (100, 150, 200):
        for lang in _LANGUAGES:
            before, original, base_requests = replay.run(None, scale, lang)
            after, candidate, requests = replay.run(css, scale, lang)
            selected = [f.name for f in candidate.filenames]
            chinese = lang == "chi"
            if (base_requests != requests or requests != ["hq_sheet.css", f"hq_sheet_{lang}.css"]
                    or [f.name for f in original.filenames] != ["hq_sheet.css"]
                    or selected != (requests if chinese else ["hq_sheet.css"])
                    or len(candidate.rules) != len(original.rules) + int(chinese)):
                raise ValueError(f"语言样式选择或解析数量不符 {lang}")
            languages[lang] = selected
            states = [None] + sorted({s for node in before.values() for s in node._css_states})
            delta = _diff(before, after, properties, states)
            if delta != (expected if chinese else {}):
                raise ValueError(f"非预期样式差异 {lang} {scale}% {delta}")
            old = _title_sizes(before, 20, scale)
            new = _title_sizes(after, size if chinese else 20, scale)
            if chinese:
                selectors, declarations = candidate.rules[-1]
                hits = [n.identifier for s in selectors for n in s.select(after["hq_sheet"])]
                if len(selectors) != 1 or hits != ["hq_name"] or declarations != {"font-size": size}:
                    raise ValueError("实际选择器、声明或命中节点不符")
                scales[str(scale)] = dict(before=old, after=new)
                changed = sorted(delta)
    return dict(
        build=25892462, css_sha256=sha256(css).hexdigest(), font_size_px=size,
        selector_hits=hits, changed_nodes=changed, scales=scales, languages=languages,
        languages_without_stock_dictionary=without_dictionary,
        stock_css_names_routed=route_count, nodes_checked=len(before), properties_checked=len(properties),
        states=["default", *states[1:]], default_rules=len(replay.mod._DEFAULT_CSS.rules),
        stock_rules=len(original.rules), unchanged_non_chinese=True, live_game_tested=False,
    )
