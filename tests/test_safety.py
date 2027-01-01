"""安全検査のテスト。シミュレーターもAPIキーも使わない"""

import pytest

from block_stacking.plan import Plan, Step
from block_stacking.safety import apply_step, block_above, check_plan, check_step

EMPTY = {"holding": None, "on": {"red": "floor", "blue": "floor", "green": "floor"}}  # 何も持っていない
HOLD = {"holding": "red", "on": {"red": None, "blue": "floor", "green": "floor"}}  # 赤を持っている
STACK = {"holding": None, "on": {"red": "blue", "blue": "floor", "green": "floor"}}  # 赤が青の上


def pick(block):
    return Step(action="pick", block=block)


def place_on(block):
    return Step(action="place_on", block=block)


def place(x, y):
    return Step(action="place", x=x, y=y)


@pytest.mark.parametrize(
    ("state", "step", "expected"),
    [
        pytest.param(HOLD, place(1.5, 0.0), "Xレンジ", id="遠すぎる"),
        pytest.param(HOLD, place(0.05, 0.0), "Xレンジ", id="近すぎる"),
        pytest.param(HOLD, place(0.5, -0.6), "Yレンジ", id="右に遠すぎる"),
        pytest.param(HOLD, place(0.5, 0.6), "Yレンジ", id="左に遠すぎる"),
        pytest.param(STACK, pick("blue"), "blueの上にブロック", id="上に赤が載っている青を掴む"),
        pytest.param(EMPTY, place(0.4, 0.25), "保持してません", id="何も持たずに床へ置く"),
        pytest.param(EMPTY, place_on("blue"), "保持してません", id="何も持たずに青の上へ置く"),
        pytest.param(HOLD, pick("blue"), "既に保持しています", id="赤を持ったまま青を掴む"),
        pytest.param(EMPTY, Step(action="pick"), "block", id="掴む積み木の指定がない"),
        pytest.param(HOLD, Step(action="place", x=0.5), "x か y", id="置く場所の指定が足りない"),
    ],
)
def test_check_step_stops(state, step, expected):
    assert expected in check_step(state, step)


@pytest.mark.parametrize(
    ("state", "step"),
    [
        pytest.param(EMPTY, Step(action="pick", block="red", x=9.0, y=9.0), id="pickのxとyは使わない"),
        pytest.param(STACK, pick("red"), id="積んである上の赤を掴む"),
        pytest.param(HOLD, place_on("blue"), id="持っている赤を青の上へ置く"),
        pytest.param(HOLD, place(0.4, 0.25), id="持っている赤を床へ置く"),
        pytest.param(HOLD, place(0.3, -0.3), id="範囲の端"),
        pytest.param(HOLD, place(0.7, 0.3), id="範囲の反対の端"),
    ],
)
def test_check_step_passes(state, step):
    assert check_step(state, step) is None


@pytest.mark.parametrize(
    ("state", "steps", "stop_at"),
    [
        pytest.param(
            EMPTY, [pick("red"), place_on("blue"), pick("green"), place_on("red")], None, id="3段に積む"
        ),
        pytest.param(STACK, [pick("red"), place(0.4, 0.25), pick("blue")], None, id="上の赤をどけて青を掴む"),
        pytest.param(HOLD, [place_on("green")], None, id="最初から赤を持っている"),
        pytest.param(EMPTY, [pick("red"), place_on("blue"), pick("blue")], 3, id="赤を載せた直後に青を掴む"),
        pytest.param(EMPTY, [pick("red"), pick("green")], 2, id="置かずに続けて掴む"),
        pytest.param(EMPTY, [pick("red"), place(0.4, 0.25), place_on("blue")], 3, id="1回掴んで2回置く"),
        pytest.param(EMPTY, [pick("red"), place(1.5, 0.0)], 2, id="掴んでから届かない場所に置く"),
    ],
)
def test_check_plan(state, steps, stop_at):
    problem = check_plan(Plan(message="", steps=steps), state)
    assert (problem and problem[0]) == stop_at


def test_apply_step_does_not_change_original():
    picked = apply_step(EMPTY, pick("red"))
    stacked = apply_step(picked, place_on("blue"))

    assert EMPTY["holding"] is None and EMPTY["on"]["red"] == "floor"
    assert picked == HOLD
    assert stacked == STACK
    assert block_above(stacked, "blue") == "red"
