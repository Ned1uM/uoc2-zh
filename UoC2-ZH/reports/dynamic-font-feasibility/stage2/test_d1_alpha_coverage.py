"""Portable fixture checks. Use --native --wheel ... --archives ... for Windows replay."""
from contextlib import ExitStack
import json
from io import BytesIO
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_alpha_coverage as cov
import d1_replay as replay


def fixture():
    rows = json.loads((HERE.parents[2] / "translation_status.json").read_bytes())["entries"]
    roster = json.loads((HERE / "d1-roster.json").read_bytes())["pairs"]
    titles = {r["n"]: r["text"] for r in rows if str(r["n"]) in roster}
    return titles, {r["k"]: r["text"] for r in rows}


class CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.titles, cls.strings = fixture()
        cls.old = set("".join(cls.titles.values()) + "".join(replay.fallback_words()[0]))
        cls.new = cls.old | cov.EXTRA

    def test_scope(self):
        self.assertEqual((len(self.old), len(self.new)), (670, 711))
        self.assertEqual(set(map(chr, range(32, 127))) - self.new, {"j"})
        other = {v for k, v in self.strings.items() if k.startswith("id_unit_name_brief_")}
        self.assertEqual(len(other - set(self.titles.values())), 13)
        self.assertFalse(set("".join(other) + "id:0123456789") - self.old)

    def test_security(self):
        expected = {self.strings["id_security_unit_name_brief"].format(1, self.strings[key])
                    for key in ("id_soviet_name_brief", "id_soviet_a_name_brief", "id_rsi_name_brief",
                                "id_norwegian_name_brief", "id_german_name_brief")}
        self.assertEqual(set(cov.SECURITY_TITLES), expected | set(cov.SECURITY_DIAGNOSTICS))
        self.assertEqual(set("".join(cov.SECURITY_TITLES)) - self.old, set("联挪社会共h"))
        self.assertFalse(set("".join(cov.SECURITY_TITLES)) - self.new)

    def test_tactical(self):
        self.assertEqual(tuple(self.titles[n] for n in cov.TACTICAL_IDS), cov.TACTICAL_TITLES)

    def test_version_guard(self):
        self.assertEqual(cov.BASE_SHA, json.loads((HERE / "d1-replay.json").read_bytes())["expanded_base_sha256"])
        with self.assertRaises(ValueError):
            cov.extend(b"", b"")


def generated_titles(p, strings):
    """Run the native numbering and name functions on a synthetic empty force pool."""
    import d1_isolation as iso
    modules = ("uoc2/state/proxy/game_proxy.pyc", "uoc2/state/game/game.pyc",
               "tools/localization.pyc", "uoc2/game_world/ctrl.pyc")
    assert iso.digest({m: p.sha(p.LIB / m) for m in modules}) == (
        "1a5a27cdd0cebf52a6abca467934a7cba81c12b21fdd0daeace776da05044bcf")
    app = NS(debug=NS(production=True), settings=NS(debug=NS(default_to_eng=False)))
    env = {"app": app, "logger": NS(error=lambda _: None)}
    loc = NS(_lang="chi", DEFAULT_LANG="eng", _lang_strings=strings, _default_lang_strings={})
    for method in ("is_str_id", "is_str_id_plural"):
        setattr(loc, method, p.native(modules[2], "LocalizationManager." + method, env))
    lookup = p.native(modules[2], "LocalizationManager.get", env)
    app.locale = NS(get=lambda *args: lookup(loc, *args))
    namespace = {"globals": NS(app=app)}
    security = p.native(modules[0], "GameProxy.get_security_unit_next_names",
                        {"__builtins__": {"__import__": lambda name, *_: namespace[name]}})
    number = p.native(modules[1], "Game.get_security_unit_next_number", {})
    proxy = NS(get_security_unit_next_number=lambda country: number(NS(security_units={}), country))
    countries = p.yaml.safe_load((p.BASE / "data/entity_types/nationalities.yml").read_bytes())
    outputs = [security(proxy, country)[0] for country in countries]
    assert len(outputs) == 40 and set(cov.SECURITY_TITLES) <= set(outputs)
    assert {text for text in outputs if "ERR:" in text} == set(cov.SECURITY_DIAGNOSTICS)

    # Tactical card tooltips take the campaign unit, not the template at n=5013.
    tactical = []
    for package in ("base", *(f"dlc{i}" for i in range(1, 11))):
        campaigns = p.GAME / "_packages" / package / "data/campaigns"
        for main in campaigns.glob("*.usc/main.yml"):
            doc = p.yaml.load(main.read_bytes(), Loader=p.yaml.CSafeLoader)
            cards = [c for c in doc.get("card_type_units", []) if c["card_type"].startswith("tactical_")]
            if cards:
                units = p.yaml.load(main.with_name("units.yml").read_bytes(), Loader=p.yaml.CSafeLoader)
                keys = {u["id"]: u.get("name_brief") for u in units}
                tactical.extend(strings[keys[c["unit_id"]]] for c in cards)
    assert len(tactical) == 14 and set(tactical) == set(cov.TACTICAL_TITLES)
    return outputs + tactical


def native(args):
    """Read trusted local inputs only. All font buffers and SDL surfaces stay in memory."""
    if not __debug__ or not sys.dont_write_bytecode:
        raise RuntimeError("Run with -B, without optimization")
    sys.path.insert(0, str(args.wheel.resolve()))
    import d1_context as ctx
    import d1_prefix as prefix
    from fontTools.ttLib import TTFont
    titles, strings = fixture()
    outputs = generated_titles(ctx.p, strings)
    source = ctx.load_source(args.archives / "smiley-sans-v2.0.1.zip")
    base = replay.expanded_base({"smiley": source}, titles)
    small = cov.extend(base, source)
    full = cov.extend(base, source, full=True)
    with patch.object(cov, "EXTRA", cov.EXTRA | {"j"}):
        plus_j = cov.extend(base, source)
    assert replay.sha(small) == "520c5f1f963f43136aa724e578e3936caaa707ac3dd66663113afe9de151b6a5"
    for blob, count, gids in ((small, 711, 6086), (full, 9440, 14807)):
        font = TTFont(BytesIO(blob))
        cmap = font.getBestCmap()
        assert (len(cmap), len(font.getGlyphOrder())) == (count, gids)
        assert all(cmap.get(ord(c)) not in (None, ".notdef") for c in "".join(outputs))
    sample = {titles[n]: tier for n, tier in list(prefix.load_selection().items())[:3]}
    mixed = prefix.build_with_prefixes(small, sample, sample)
    old = sorted(map(chr, TTFont(BytesIO(base)).getBestCmap()))
    sdl, ttf = ctx.bind_game(ctx.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    assert ttf.TTF_Init() == 0
    try:
        for size, changed in ((22, "f"), (33, "f"), (44, "bd")):
            with ExitStack() as stack:
                a, b, c, d, e = [stack.enter_context(ctx.font_handle(sdl, ttf, blob, size))
                                 for blob in (base, small, plus_j, full, mixed)]
                assert all(draw(a, ch) == draw(b, ch) for ch in old)
                assert "".join(ch for ch in old if draw(a, ch) != draw(c, ch)) == changed
                assert any(draw(a, ch) != draw(d, ch) for ch in "山师线")
                for title in sample:
                    assert draw(b, title) != draw(e, title)
                    for text in ("联" + title, title + "h", title + "挪"):
                        assert draw(b, text) == draw(e, text)
                print(f"{size} px: 670 stable, adding j changed {changed}, boundary guards OK")
    finally:
        ttf.TTF_Quit()


if __name__ == "__main__":
    if "--native" in sys.argv:
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--native", action="store_true")
        parser.add_argument("--wheel", type=Path, required=True)
        parser.add_argument("--archives", type=Path, required=True)
        native(parser.parse_args())
    else:
        unittest.main()
