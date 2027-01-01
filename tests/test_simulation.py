"""ロボットを実際に動かすテスト。LLMの代わりに、決まった手順を返す関数を使う"""

import numpy as np
import pytest

from block_stacking.plan import Plan, Step

pytestmark = pytest.mark.simulation


@pytest.fixture(scope="module")
def shared_sim():
    pytest.importorskip("genesis")
    from block_stacking.simulation import Simulation

    return Simulation()


@pytest.fixture
def sim(shared_sim):
    shared_sim.reset()
    return shared_sim


def command(sim, *steps, message=""):
    """手順 steps を返すLLMがいるつもりで safe_command を実行し、(problem, 動いた距離) を返す"""
    from block_stacking.command import safe_command

    def positions():
        return np.array([sim.block_pos(name) for name in sim.blocks] + [sim.hand_pos()])

    before = positions()
    plan = Plan(message=message, steps=list(steps))
    _, problem = safe_command(sim, lambda text, state_text: plan, "(テスト)")
    return problem, np.abs(positions() - before).max()


def test_stack_three(sim):
    problem, _ = command(
        sim,
        Step(action="pick", block="green"),
        Step(action="place_on", block="blue"),
        Step(action="pick", block="red"),
        Step(action="place_on", block="green"),
    )
    assert problem is None
    assert sim.state() == {"holding": None, "on": {"red": "green", "blue": "floor", "green": "blue"}}


def test_place_and_hold(sim):
    problem, _ = command(
        sim,
        Step(action="pick", block="red"),
        Step(action="place", x=0.40, y=0.25),
        Step(action="pick", block="green"),
    )
    assert problem is None
    assert np.linalg.norm(sim.block_pos("red")[:2] - [0.40, 0.25]) < 0.01
    assert sim.held_block() == "green"


def test_dangerous_plan_does_not_move(sim):
    problem, moved = command(sim, Step(action="pick", block="red"), Step(action="place", x=1.5, y=0.0))
    assert problem[0] == 2
    assert moved < 0.005


def test_refused_by_llm(sim):
    problem, moved = command(sim, message="黄色い積み木はありません")
    assert problem == (0, "黄色い積み木はありません")
    assert moved < 0.005
