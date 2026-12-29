"""从正式 D2 字体派生固定英文的整串替换。输入和输出均为内存中的字节。"""

from io import BytesIO
from unicodedata import category

from fontTools import subset  # 启用 D2 编译器沿用的 OpenType 查找重排接口。
from fontTools.otlLib.builder import buildLigatureSubstSubtable, buildLookup, buildMultipleSubstSubtable
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

from d1_serif_roster_font import _context_subtables


POSTSCRIPT_NAMES = {"UoC2D2Score4-Bold", "UoC2D2Bonus4-Bold"}
TALLINN = "Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师"
TALLINN_PREFIX = "Destroy "


def _sequences(cmap, replacements):
    def glyphs(text):
        if not text or any(category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in text):
            raise ValueError(f"整串规则需要非空的单行文本 {text!r}")
        try:
            return tuple(cmap[ord(char)] for char in text)
        except KeyError as error:
            raise ValueError(f"字体缺少 U+{error.args[0]:04X}，规则文本为 {text!r}") from error

    sequences = {}
    for text, display in replacements.items():
        source, target = glyphs(text), glyphs(display)
        if sequences.setdefault(source, target) != target:
            raise ValueError(f"同一字形序列有不同输出 {text!r}")
    return dict(sorted(sequences.items()))


def _tallinn_glyphs(table, source):
    """取正式版整串 calt 的已调整字形，只保留中文段。"""
    lookups = table.LookupList.Lookup
    records = [entry for entry in table.FeatureList.FeatureRecord if entry.FeatureTag == "calt"]
    candidates = {index for entry in records for index in entry.Feature.LookupListIndex}
    first, *tail = source
    matches = []
    for index in sorted(candidates):
        for wrapper in lookups[index].SubTable:
            if getattr(wrapper, "ExtensionLookupType", None) != 6:
                continue
            sub = wrapper.ExtSubTable
            if sub.Format != 2 or first not in sub.Coverage.glyphs:
                continue
            classes = sub.InputClassDef.classDefs
            group = sub.ChainSubClassSet[classes[first]]
            expected = [classes.get(glyph, 0) for glyph in tail]
            for rule in group.ChainSubClassRule:
                if not rule.Backtrack and not rule.LookAhead and rule.Input == expected:
                    matches.append(rule.SubstLookupRecord)
    if len(matches) != 1:
        raise ValueError("正式字体缺少唯一的塔林整串缩放规则")
    positions = {}
    for action in matches[0]:
        original = source[action.SequenceIndex]
        lookup = lookups[action.LookupListIndex]
        if lookup.LookupType != 1:
            raise ValueError("塔林原版位置应是单字形替换")
        result, = [sub.mapping[original] for sub in lookup.SubTable if original in sub.mapping]
        positions[action.SequenceIndex] = result
    first_chinese = len(TALLINN_PREFIX)
    if any(index not in positions for index in range(first_chinese, len(source))):
        raise ValueError("塔林原版规则未提供全部中文位置的字形")
    return tuple(positions[index] for index in range(first_chinese, len(source)))


def _record(index):
    record = ot.SubstLookupRecord()
    record.SequenceIndex = 0
    record.LookupListIndex = index
    return record


def _insert_rules(table, sequences, glyph_map):
    ccmp = [entry.Feature for entry in table.FeatureList.FeatureRecord if entry.FeatureTag == "ccmp"]
    if len(ccmp) != 1 or not ccmp[0].LookupListIndex or getattr(table, "FeatureVariations", None):
        raise ValueError("这份 D2 字体没有预期的 ccmp 特性")
    feature, = ccmp
    anchor = min(feature.LookupListIndex)
    lookups = table.LookupList.Lookup
    first_helper = len(lookups)

    # 同一条受保护规则先把输入合并到首字形，再从该字形展开目标。
    # 两步只由上下文查找调用，因此普通的 D、K、R 无需占用新码位或字形。
    collapse = buildLigatureSubstSubtable({source: source[0] for source in sequences if len(source) > 1})
    helpers = [buildLookup([collapse], table="GSUB")] if collapse else []
    expanded = {}
    contextual = []
    for source in sorted(sequences, key=lambda run: (-len(run), run)):
        target = sequences[source]
        key = source[0], target
        if key not in expanded:
            expanded[key] = first_helper + len(helpers)
            subtable = buildMultipleSubstSubtable({source[0]: target})
            helpers.append(buildLookup([subtable], table="GSUB"))
        actions = [_record(first_helper)] if len(source) > 1 else []
        contextual.append((source, [*actions, _record(expanded[key])]))

    guarded = buildLookup(list(_context_subtables(contextual, glyph_map)), table="GSUB", extension=True)
    lookups.extend((*helpers, guarded))
    table.LookupList.LookupCount = len(lookups)
    gate = len(lookups) - 1
    feature.LookupListIndex.insert(0, gate)
    feature.LookupCount = len(feature.LookupListIndex)
    # 在原 ccmp 之前完成替换，旧查找彼此间仍按正式顺序运行。
    order = [*range(anchor), gate, *range(anchor, gate)]
    table.LookupList.subset_lookups(order)
    table.FeatureList.subset_lookups(order)


def build_face(original: bytes, replacements: dict[str, str]) -> bytes:
    """在同一次排字收到的完整字形序列上替换，并沿用原有缩放和定位。"""
    if not replacements:
        return original
    with TTFont(BytesIO(original), lazy=True, recalcBBoxes=False, recalcTimestamp=False) as font:
        name = font["name"].getDebugName(6)
        if name not in POSTSCRIPT_NAMES:
            raise ValueError("需要正式增强的 Score4 或 Bonus4 粗体")
        cmap = font.getBestCmap()
        table = font["GSUB"].table
        sequences = _sequences(cmap, replacements)
        if name == "UoC2D2Score4-Bold" and replacements.get(TALLINN) == TALLINN.removeprefix(TALLINN_PREFIX):
            source = tuple(cmap[ord(char)] for char in TALLINN)
            sequences[source] = _tallinn_glyphs(table, source)
        _insert_rules(table, sequences, font.getReverseGlyphMap())
        output = BytesIO()
        font.save(output, reorderTables=False)
        return output.getvalue()
