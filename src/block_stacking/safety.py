"""手順の安全検査。ロボットを動かさずに、状態を頭の中で進めながら調べる"""

from typing import TypedDict

from block_stacking.config import X_RANGE, Y_RANGE
from block_stacking.plan import Plan, Step

# (手順の番号, 理由)。番号 0 は、LLMが手順を作らずに断ったことを表す
Problem = tuple[int, str]


class State(TypedDict):
    """積み木と手の状態"""

    holding: str | None  # 手に持っている積み木
    on: dict[str, str | None]  # 何の上にあるか("floor" か積み木の名前。手の中なら None)


def block_above(state: State, name: str) -> str | None:
    """name の上に載っている積み木の名前(なければ None)"""
    for other, below in state["on"].items():
        if below == name:
            return other
    return None


def apply_step(state: State, step: Step) -> State:
    """手順を1つ実行し終えたときの状態を計算する(元の state は変えない)"""
    on = dict(state["on"])
    if step.action == "pick":
        on[step.block] = None
        return {"holding": step.block, "on": on}

    on[state["holding"]] = step.block if step.action == "place_on" else "floor"
    return {"holding": None, "on": on}


def check_step(state: State, step: Step) -> str | None:
    """この状態で step を実行してよいか調べる。問題があれば理由、なければ None を返す"""
    if step.action in ("pick", "place_on") and step.block is None:
        return f"{step.action} に block がありません"
    if step.action == "place" and (step.x is None or step.y is None):
        return "place に x か y がありません"

    # 置く場所が範囲内か
    if step.action == "place":
        if not (X_RANGE[0] <= step.x <= X_RANGE[1]):
            return "placeしようとした場所はXレンジの範囲外です。"
        if not (Y_RANGE[0] <= step.y <= Y_RANGE[1]):
            return "placeしようとした場所はYレンジの範囲外です。"

    # 掴む積み木の上に何か載っていないか
    if step.action == "pick" and block_above(state, step.block):
        return f"{step.block}の上にブロックがあります"

    # 手の状態が合っているか
    if step.action in {"place", "place_on"} and not state["holding"]:
        return f"アクション[{step.action}]を実行しようとしましたが、ブロックを保持してません"
    if step.action == "pick" and state["holding"]:
        return f"アクション[{step.action}]を実行しようとしましたが、ブロックを既に保持しています"

    return None


def check_plan(plan: Plan, state: State) -> Problem | None:
    """手順を最初から順に検査する。問題があれば (手順の番号, 理由)、なければ None を返す"""
    for i, step in enumerate(plan.steps, 1):
        reason = check_step(state, step)
        if reason:
            return i, reason
        state = apply_step(state, step)
    return None
