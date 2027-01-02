"""ロボットを実際に動かすテスト。Gemini の代わりに、決まった手順を返すにせもののLLMを使う"""

import numpy as np
import pytest

from llm import Plan, Step

pytestmark = pytest.mark.simulation


@pytest.fixture(scope="module")
def built_robot():
    import robot

    robot.build_scene()
    return robot


@pytest.fixture
def command(built_robot, monkeypatch):
    """手順を渡すと safe_command を実行し、(problem, 動いた距離) を返す関数"""
    import main

    robot = built_robot
    robot.reset()

    def positions():
        return np.array([robot.block_pos(n) for n in robot.blocks] + [robot.tonp(robot.hand.get_pos())])

    def run(*steps, message=""):
        plan = Plan(message=message, steps=list(steps))
        monkeypatch.setattr(main, "ask_llm", lambda text, state_text: plan)
        before = positions()
        _, problem = main.safe_command("(テスト)")
        return problem, np.abs(positions() - before).max()

    return run


def test_stack_three(built_robot, command):
    problem, _ = command(
        Step(action="pick", block="green"),
        Step(action="place_on", block="blue"),
        Step(action="pick", block="red"),
        Step(action="place_on", block="green"),
    )
    assert problem is None
    assert built_robot.current_state() == {
        "holding": None,
        "on": {"red": "green", "blue": "floor", "green": "blue"},
    }


def test_place_and_hold(built_robot, command):
    problem, _ = command(
        Step(action="pick", block="red"),
        Step(action="place", x=0.40, y=0.25),
        Step(action="pick", block="green"),
    )
    assert problem is None
    assert np.linalg.norm(built_robot.block_pos("red")[:2] - [0.40, 0.25]) < 0.01
    assert built_robot.held_block() == "green"


def test_dangerous_plan_does_not_move(command):
    problem, moved = command(Step(action="pick", block="red"), Step(action="place", x=1.5, y=0.0))
    assert problem[0] == 2
    assert moved < 0.005


def test_refused_by_llm(command):
    problem, moved = command(message="黄色い積み木はありません")
    assert problem == (0, "黄色い積み木はありません")
    assert moved < 0.005
