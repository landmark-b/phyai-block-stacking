"""言葉の指示 → 手順 → 安全検査 → 実行 をつなぐ"""

from collections.abc import Callable

from block_stacking.plan import Plan
from block_stacking.safety import Problem, check_plan
from block_stacking.simulation import Simulation
from block_stacking.skills import run_plan

# (言葉の指示, 今の状態の文章) を受け取り、手順を返す関数
Planner = Callable[[str, str], Plan]


def verdict(problem: Problem | None) -> str:
    """検査の結果を1行の文章にする(動画の字幕にも使う)"""
    if problem is None:
        return "検査OK: 実行"
    number, reason = problem
    return f"LLMが断った: {reason}" if number == 0 else f"検査で止めた(手順{number}): {reason}"


def run_if_safe(sim: Simulation, plan: Plan) -> Problem | None:
    """手順を全部検査し、問題がないときだけロボットを動かす"""
    if not plan.steps:
        problem = (0, plan.message)
    else:
        problem = check_plan(plan, sim.state())

    print(verdict(problem))
    if problem is None:
        run_plan(sim, plan)
    return problem


def safe_command(sim: Simulation, planner: Planner, text: str) -> tuple[Plan, Problem | None]:
    """言葉の指示を検査し、安全なときだけロボットを動かす"""
    print("指示:", text)
    plan = planner(text, sim.describe())
    print("説明:", plan.message)
    return plan, run_if_safe(sim, plan)
