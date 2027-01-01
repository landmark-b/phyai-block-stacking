"""積み木を掴む・置く・積む動作と、手順の実行"""

from block_stacking.config import BLOCK, HAND_OFFSET, MARGIN, SAFE_Z
from block_stacking.plan import Plan
from block_stacking.simulation import Simulation


def pick(sim: Simulation, name: str):
    """name の積み木を掴んで、SAFE_Z まで持ち上げる"""
    x, y, z = sim.block_pos(name)
    sim.move_to([x, y, SAFE_Z])
    sim.move_to([x, y, z + HAND_OFFSET])
    sim.grasp()
    sim.move_to([x, y, SAFE_Z])


def place(sim: Simulation, x: float, y: float, z: float = BLOCK / 2):
    """持っている積み木を、中心が (x, y, z) に来るように置く"""
    sim.move_to([x, y, SAFE_Z])
    sim.move_to([x, y, z + HAND_OFFSET])
    sim.release()
    sim.move_to([x, y, SAFE_Z])


def place_on(sim: Simulation, target: str):
    """持っている積み木を、target の積み木の上に置く"""
    x, y, z = sim.block_pos(target)
    place(sim, x, y, z + BLOCK + MARGIN)


def run_plan(sim: Simulation, plan: Plan):
    """手順を上から順番に実行する"""
    for i, step in enumerate(plan.steps, 1):
        print(f"  {i}. {step}")
        match step.action:
            case "pick":
                pick(sim, step.block)
            case "place":
                place(sim, step.x, step.y)
            case "place_on":
                place_on(sim, step.block)
            case _:
                raise ValueError(f"知らない action: {step.action}")
