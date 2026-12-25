"""Locate selected dynamically constructed keys in stock game data."""

from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "UoC2-phase1" / "vendor"))
import yaml


Reference = tuple[str, int, str]


def _read(path: Path):
    with path.open(encoding="utf-8") as stream:
        return yaml.compose(stream, Loader=yaml.CSafeLoader)


def _fields(node):
    if not isinstance(node, yaml.MappingNode):
        return {}
    return {key.value: (key, value) for key, value in node.value}


def _items(node):
    return node.value if isinstance(node, yaml.SequenceNode) else ()


def collect(game: Path, names: set[str]) -> dict[str, list[Reference]]:
    """Return stock resource locations for the supported keys in names."""
    packages = game / "_packages"
    references = defaultdict(set)

    def add(key, source, mark, note):
        if key in names:
            references[key].add((source.relative_to(packages).as_posix(), mark.start_mark.line + 1, note))

    for campaign in sorted(packages.glob("*/data/campaigns/*.usc")):
        main_file = campaign / "main.yml"
        fields = _fields(_read(main_file))
        _, rename_groups = fields.get("hq_renames", (None, None))
        roots = {}
        for group in _items(rename_groups):
            ids = _items(group)
            for ident in ids:
                roots.setdefault(ident.value, ids[0].value)

        campaign_id = campaign.stem
        army_campaign = "west" if campaign_id == "france" else campaign_id
        hqs_file = campaign / "hqs.yml"
        for hq in _items(_read(hqs_file)):
            mark, ident = _fields(hq)["id"]
            root = roots.get(ident.value, ident.value)
            for slot in range(1, 6):
                add(
                    f"id_hq_army_text_{army_campaign}_{root}_{slot}", hqs_file, mark,
                    f"CampaignCtrl._create_army_text · {campaign_id} 司令部 {ident.value}，"
                    f"按编号 {root} 取部队沿革第 {slot} 段",
                )

        _, milestones = fields.get("milestones", (None, None))
        for ident, (mark, _) in _fields(milestones).items():
            key = f"id_super_tooltip_milestone_{campaign_id}_{ident}"
            add(key, main_file, mark, f"MilestoneInfo · {campaign_id} 里程碑 {ident} 的提示正文")
            add(
                key + "_details", main_file, mark,
                f"MilestoneInfo / milestone_super_tooltip · {campaign_id} 里程碑 {ident} 的提示详情",
            )

    tooltips_file = packages / "base/config/tooltips.yml"
    _, widgets = _fields(_read(tooltips_file))["widget_tooltips"]
    for window, (_, entries) in _fields(widgets).items():
        for widget, (_, entry) in _fields(entries).items():
            fields = _fields(entry)
            mark, tooltip = fields.get("tooltip", (None, None))
            if tooltip is not None and tooltip.tag == "tag:yaml.org,2002:str" and tooltip.value == "auto":
                add(
                    f"id_tooltip_{window}_{widget}", tooltips_file, mark,
                    f"Tooltips.load_tooltips · {window}.{widget} 以 tooltip: auto 取普通提示",
                )
            mark, super_tip = fields.get("super", (None, None))
            if super_tip is not None and super_tip.tag == "tag:yaml.org,2002:str" and super_tip.value == "auto":
                add(
                    f"id_super_tooltip_{window}_{widget}", tooltips_file, mark,
                    f"Tooltips.load_tooltips · {window}.{widget} 以 super: auto 取详细提示",
                )

    return {key: sorted(refs) for key, refs in sorted(references.items())}
