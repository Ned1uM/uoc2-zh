"""Build 25892462, T1. Closed offline calls only. Never import game modules or contact Steam."""
import argparse
import dis
from itertools import product
from pathlib import Path
import sys
from types import SimpleNamespace as NS, FunctionType

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from baseline import ZH, REPORTS, WORK, PINS, read, js, outputs, require, sha
from prepare import P
from delta import yaml
sys.path.insert(0, str(REPORTS/"localization-trace"))
import probe

FILES = {
    "state/game/actions/card":"f643e20c595e91117bd3bd14212a44bda9be4426b1120a0c815a21e6ed1098fe",
    "state/game/actions/combat":"c16cbd77067e4368a2d80e3b7bf9658c3e0dbb61c41ea83c798e7cb6306e4a5b",
    "state/game/game":"5786c31e62d79e3f9096ecaf7bbbe1ef0826911204aa3e8f8e7f7fed7af40e21",
    "state/gamelike/gamelike":"2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    "game_world/ctrl":"627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    "main_screen/campaign_ctrl":"9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
    "state/proxy/game_proxy":"ab385050ab961f0f690c3e329fc26599080e9355439bc2ecbd9a8253b479f6dd",
    "state/campaign/campaign":"0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    "state/game/actions/hq_combat":"52bb5d0ad686453c6ec89840788cf9df6a0dec6916b5d29009a49203bcf7289a"
}
CODES = {}
GAME = "state/game/game"
PROXY = "state/proxy/game_proxy"
CARD = "state/game/actions/card"


def load():
    for name, expected in FILES.items():
        path = P.parent/"lib/uoc2"/(name+".pyc")
        require(sha(path) == expected, "engine changed " + name)
        CODES[name] = list(probe.codes(probe.read_code(path.read_bytes())))


def pick(file, qual):
    code, = [c for c in CODES[file] if c.co_qualname == qual]
    return code


def call(file, qual, **scope):
    return FunctionType(pick(file,qual), {"__builtins__":dict(any=any, all=all, vars=vars), **scope})


def nop(*args, **kwargs):
    pass


class StopAtScreen(Exception):
    pass


def stop(name):
    require(name == "victory.yml", "unexpected view")
    raise StopAtScreen


class Own(list):
    def __eq__(self, value):
        return [x == value for x in self]


def logical_and(a, b):
    return [x and y for x, y in zip(a, b, strict=True)]


def achievements():
    earned = []
    mock = NS(steam_api=NS(get_achievement=lambda _: False, set_achievement=earned.append,
                           inc_stat=nop, store_stats=nop), sounds=NS(play=nop))
    segment = call("main_screen/campaign_ctrl","CampaignCtrl._segment_finished",app=mock)
    victory = call("game_world/ctrl","GameWorldCtrl._show_end_game_dialog",app=mock,YAMLEdit=stop)
    end = []
    for score, stars, all_gold in product((6999,7000,7001),(4,5,6),(False,True)):
        # Inject the return values of the save-dependent queries without reading a save.
        campaign = NS(campaign_id="west", is_lost=False, can_get_victory_achivement=lambda: True,
                      num_golden_star_scenarios=lambda: stars, all_scenarios_golden_star=lambda: all_gold, score=score)
        earned.clear()
        segment(NS(campaign=campaign, tutorial=False, _update_campaign_bar=nop, _show_main_map=nop))
        require(("FIVE_STAR_GENERAL" in earned) == (score >= 7000) and
                ("OPERATIONAL_ARTIST" in earned) == (stars >= 5) and
                ("GOLDEN_STAR" in earned) == all_gold and "VICTORY_IN_THE_WEST" in earned, "threshold")
        end.append(dict(score=score, gold_count=stars, all_gold=all_gold, calls=list(earned)))

    class Proxy:
        difficulty = "normal"
        every_hex_taken = call(PROXY,"GameProxy.every_hex_taken",numpy=NS(any=any,logical_and=logical_and))
        is_perfect_win = call(PROXY,"GameProxy.is_perfect_win")
        all_enemies_killed = call(PROXY,"GameProxy.all_enemies_killed")
        def debrief_info(self):
            return NS(win=True)

    campaign_end = []
    for tutorial, last, enemy, objectives in product((False,True),("taken","enemy","masked"),
                                                    (True,False),("miss","taken","end")):
        proxy = Proxy()
        proxy._game = NS(turn_seq=["axis","allies"], own=Own([0,0 if last=="taken" else 1]),
                         get_playable_not_sea_coast=lambda:[True,last!="masked"],
                         units={1:NS(faction="axis",kia=False),2:NS(faction="allies",kia=not enemy)})
        proxy._gamelike = NS(get_objectives=lambda side: [
            NS(captured=True,end_game_captured=False),
            NS(captured=objectives=="taken",end_game_captured=objectives=="end")])
        earned.clear()
        try:
            victory(NS(game_proxy=proxy,tutorial=tutorial),False)
        except StopAtScreen:
            pass
        else:
            raise ValueError("did not stop before view")
        expected = {"OFF_TO_A_GOOD_START"}
        if last != "enemy":
            expected.add("OPERATION_OBSSESSIVE")
        if not enemy:
            expected.add("WIPEOUT")
        if objectives!="miss":
            expected.add("FULL_MARKS")
        require(set(earned) == (set() if tutorial else expected), "scenario conditions")
        campaign_end.append(dict(tutorial=tutorial, last_hex=last, enemy_present=enemy,
                                 last_objective=objectives, calls=list(earned)))
    return dict(campaign=end,scenario_win=campaign_end)


def cards(entries):
    paths = sorted(P.glob("*/data/entity_types/cards/*.yml"))
    deck, references = {}, {}
    for path in paths:
        obj = yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader)
        deck[path.stem] = obj
        references[path.relative_to(P).as_posix()] = dict(sha=sha(path), **{
            k:obj[k] for k in ("title","subtitle","description","meta_type","persistent","reward","reward_2",
                               "theater_asset","theater_asset_2","recoup") if k in obj})
    require(len(deck)==len(paths)==39, "card count")
    by_key = {r["k"]: r["n"] for r in entries}
    hits = {by_key[o[k]] for o in deck.values() for k in ("title","subtitle","description")}
    require(len(hits) == 70 and 11699 in hits, "baseline cards")
    skins = sorted(P.glob("*/data/entity_types/card_reskins/*.yml"))
    require(len(skins)==10, "card reskins")
    for f in skins:
        values=yaml.load(f.read_bytes(),Loader=yaml.CSafeLoader)
        references[f.relative_to(P).as_posix()] = dict(sha=sha(f),**values)
        hits.update(by_key[k] for k in values.values())
    require(hits==set(range(502,581))|{11699}, "card sources")
    require(sum(o["description"]==entries[545]["k"] for o in deck.values())==10, "survival cards")

    class Action:
        _apply_card_deck = call(CARD,"_BasePlayCard._apply_card_deck")
        use = call(CARD, "PlayCard.apply",SimpleNamespace=NS)
        validate = call(CARD,"PlayCard.check_action")
        _ar = None
        def _check_card(self,game):
            pass
    # The class body is not executed. Recover its three constant (n, single-use) pairs.
    const = pick(CARD,"PlayCard").co_consts
    names, = [v for v in const if v==("asset_1","uses_1","uses_3")]
    values = [v for v in const if type(v)==tuple and len(v)==2 and type(v[1])==bool]
    require(values == [(1,False),(1,True),(3,True)], "changed card rewards")
    Action._REWARD_DATA = dict(zip(names,values,strict=True))
    rewards = {}
    for kind, goal in [("air_fleet_axis",[("air_attack",1,False),("flying_artillery",1,True)]),
                       ("air_hq_axis",[("flying_artillery",1,True),("long_range_recon",3,True)])]:
        action = Action()
        action._card = NS(**deck[kind],position=0)
        received = []
        game = NS(campaign=NS(remove_card=nop), phase=0, theater_assets=[[]],
                  add_theater_asset_num=lambda *args:received.append(args))
        action.validate(game)
        action.use(game)
        require(received==goal,kind)
        rewards[kind] = received
    refill = call(CARD,"PowerHQ.apply")
    points = []
    for current in (2,5,9):
        action = Action()
        action._card = NS(**deck["power_hq_axis"],used=False)
        action._hq = NS(cp=1,current_max_cp=current,get_view_object=nop)
        refill(action,NS())
        require(action._hq.cp==current and action._card.used,"PowerHQ")
        points.append([1, action._hq.cp])
    recoup = call("state/campaign/campaign","Campaign.recoup_card")
    refund = []
    for used in (False, True):
        campaign = NS(card_deck=[NS(used=used,**deck["arty_prep_soviet"])],prestige=100)
        recoup(campaign,0)
        require(campaign.prestige == (100 if used else 110) and not campaign.card_deck, "recoup")
        refund.append(dict(used=used,prestige_after=campaign.prestige))
    action=Action()
    action._card=NS(used=False,**deck["arty_prep_soviet"])
    game=NS(arty_prep=False)
    game.set_arty_prep_flag=lambda:call(GAME,"Game.set_arty_prep_flag")(game)
    call(CARD,"ArtyPrep.apply")(action,game)
    require(game.arty_prep and action._card.used,"arty prep")
    return dict(files=references, rewards=rewards, cp_before_after=points, recoup_from_100=refund,
                artillery_flag=game.arty_prep)


def run():
    require(sha(WORK)==PINS[WORK], "working YAML")
    load()
    entries=read(ZH/"translation_status.json")["entries"]
    return dict(build=25892462, game_launched=False, steam_called=False, save_access=False,
                modules=FILES, achievements=achievements(), cards=cards(entries))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--record",action="store_true")
    args=p.parse_args()
    outputs(HERE,{"events.json":js(run())},args.record)
