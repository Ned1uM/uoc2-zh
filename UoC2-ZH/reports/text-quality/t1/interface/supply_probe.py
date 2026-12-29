"""隔离回放原版的缺补状态上限，既不读存档也不运行游戏进程。"""

import argparse
from hashlib import sha256
import marshal
from pathlib import Path
from types import CodeType, FunctionType, SimpleNamespace


UNIT_SHA = "b821468cfa15fe666a2179ac9d834d28b0f2e139ef7172b3cfdaf687bc8eb8fa"


def code_tree(code):
    yield code
    for child in code.co_consts:
        if isinstance(child, CodeType):
            yield from code_tree(child)


def run(game):
    raw = (game / "lib/uoc2/state/entities/unit.pyc").read_bytes()
    if sha256(raw).hexdigest() != UNIT_SHA:
        raise ValueError("单位规则与 Build 25892462 的已查样本不一致")
    codes = {code.co_qualname: code for code in code_tree(marshal.loads(raw[16:]))}
    scope = {"__builtins__": {"max": max, "min": min}, "unit_suppress_by_exp": (3, 2, 1, 1)}
    native = FunctionType(codes["UnitState.apply_supply"], scope)
    shed = FunctionType(codes["UnitState.shed_stragglers"], scope)
    unit = SimpleNamespace(supply=3, exp=1, _loss_queue=[], sup_st=0, act_st=6, tot_act=6,
                           weak=False, kia=False, tot_all=6, calc_is_unit_supplied=lambda _: False,
                           uv=(0, 0), _gamelike=SimpleNamespace(can_place_stragglers=lambda _: False))
    unit.shed_stragglers = lambda changes: shed(unit, changes)

    def losses(count, suppressed, *, kill_unit):
        if suppressed or kill_unit:
            raise ValueError("本例只回放仍有足够兵力的流失分支")
        unit.tot_all -= count
        unit.sup_st -= count
        unit.kia = not unit.tot_all

    unit.apply_losses = losses
    result = []
    for clock in range(1, 5):
        native(unit, None, None)
        result.append((clock, unit.supply, 3 - unit.supply, unit.tot_all))
    if result != [(1, 2, 1, 6), (2, 1, 2, 6), (3, 0, 3, 6), (4, 0, 3, 3)]:
        raise ValueError("缺补档位或隔离流失模型与记录有变化")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    for turn, state, shown, steps in run(parser.parse_args().game):
        print(f"连续缺补 {turn} 回合：supply={state}，部队卡数字={shown}，模型兵力={steps}")
