"""Genesis のシーンと、ロボットアームの動き。最初に build_scene() を1回呼んでから使う"""

import genesis as gs
import numpy as np
import torch

BLOCK = 0.04  # 積み木の一辺 [m]
START = {"red": (0.55, 0.15), "blue": (0.55, -0.15), "green": (0.45, 0.0)}  # 最初の位置 (x, y)
COLOR = {"red": (0.9, 0.2, 0.2), "blue": (0.2, 0.3, 0.9), "green": (0.2, 0.8, 0.3)}

HAND_OFFSET = 0.095  # 積み木の中心から hand までの高さの差 [m]
SAFE_Z = 0.30  # 横に移動するときの hand の高さ [m]
MARGIN = 0.005  # 置くときの余裕 [m]

DT = 0.01  # シミュレーション1ステップの時間 [s]
VIDEO_SIZE = (1280, 720)

motors_dof = np.arange(7)  # 腕の7関節
fingers_dof = np.arange(7, 9)  # 指2本
home = np.array([0, -0.785, 0, -2.356, 0, 1.571, 0.785, 0.04, 0.04])
DOWN = np.array([0, 1, 0, 0])  # 手先を真下に向ける姿勢

# build_scene() で中身が入る
scene = franka = hand = cam = None
blocks = {}
gripper_closed = False


def tonp(x):
    """GenesisのTensorをnumpy配列に変換"""
    return x.cpu().numpy() if hasattr(x, "cpu") else np.asarray(x)


# ---------- シーン ----------


def build_scene():
    """床・積み木3個・ロボットアーム・カメラを用意する"""
    global scene, franka, hand, cam
    gs.init(backend=gs.gpu if torch.cuda.is_available() else gs.cpu, logging_level="warning")

    scene = gs.Scene(sim_options=gs.options.SimOptions(dt=DT), show_viewer=False)
    scene.add_entity(gs.morphs.Plane())
    for name, (x, y) in START.items():
        blocks[name] = scene.add_entity(
            gs.morphs.Box(size=(BLOCK, BLOCK, BLOCK), pos=(x, y, BLOCK / 2)),
            surface=gs.surfaces.Default(color=COLOR[name]),
        )
    franka = scene.add_entity(gs.morphs.MJCF(file="xml/franka_emika_panda/panda.xml"))
    cam = scene.add_camera(res=VIDEO_SIZE, pos=(1.8, -1.2, 1.0), lookat=(0.4, 0, 0.25), fov=37, GUI=False)
    scene.build()
    hand = franka.get_link("hand")

    # PD制御のゲインと力の上限
    franka.set_dofs_kp(np.array([4500, 4500, 3500, 3500, 2000, 2000, 2000, 100, 100]))
    franka.set_dofs_kv(np.array([450, 450, 350, 350, 200, 200, 200, 10, 10]))
    franka.set_dofs_force_range(
        np.array([-87, -87, -87, -87, -12, -12, -12, -100, -100]),
        np.array([87, 87, 87, 87, 12, 12, 12, 100, 100]),
    )
    reset()


def reset():
    """積み木とアームを最初の状態に戻す"""
    global gripper_closed
    gripper_closed = False
    franka.set_dofs_position(home)
    franka.control_dofs_position(home)
    for name, (x, y) in START.items():
        blocks[name].set_pos(np.array([x, y, BLOCK / 2]))
        blocks[name].set_quat(np.array([1, 0, 0, 0]))
        blocks[name].zero_all_dofs_velocity()
    wait(20)


# ---------- 基本の動き ----------


def hold_gripper():
    if gripper_closed:
        franka.control_dofs_force(np.array([-1.0, -1.0]), fingers_dof)  # 閉じる方向に力をかけ続ける
    else:
        franka.control_dofs_position(np.array([0.04, 0.04]), fingers_dof)  # 開いた位置を保つ


def wait(n):
    for _ in range(n):
        hold_gripper()
        scene.step()


def move_to(pos, steps=100):
    """手先を真下に向けたまま pos へ動かす。IKで目標の関節角を求め、少しずつ近づける"""
    q_start = tonp(franka.get_dofs_position())
    q_goal = tonp(franka.inverse_kinematics(link=hand, pos=np.array(pos), quat=DOWN))
    for i in range(1, steps + 1):
        q = q_start + (q_goal - q_start) * i / steps
        franka.control_dofs_position(q[:7], motors_dof)
        hold_gripper()
        scene.step()
    wait(30)


def grasp():
    """指を閉じて掴む"""
    global gripper_closed
    gripper_closed = True
    wait(60)


def release():
    """指を開いて離す"""
    global gripper_closed
    gripper_closed = False
    wait(50)


# ---------- 掴む・置く・積む ----------


def pick(name):
    """name の積み木を掴んで、SAFE_Z まで持ち上げる"""
    x, y, z = block_pos(name)  # 積み木の中心の位置
    move_to([x, y, SAFE_Z])
    move_to([x, y, z + HAND_OFFSET])

    grasp()

    move_to([x, y, SAFE_Z])


def place(x, y, z=BLOCK / 2):
    """持っている積み木を、中心が (x, y, z) に来るように置く"""
    move_to([x, y, SAFE_Z])
    move_to([x, y, z + HAND_OFFSET])

    release()

    move_to([x, y, SAFE_Z])


def place_on(target):
    """持っている積み木を、target の積み木の上に置く"""
    x, y, z = block_pos(target)
    place(x, y, z + BLOCK + MARGIN)


def run_plan(plan):
    """手順を上から順番に実行する"""
    for i, step in enumerate(plan.steps, 1):
        print(f"{i}. {step.action} block={step.block} x={step.x} y={step.y}")
        match step.action:
            case "pick":
                pick(step.block)
            case "place":
                place(step.x, step.y)
            case "place_on":
                place_on(step.block)
            case _:
                raise ValueError(f"知らない action: {step.action}")


# ---------- 今の状態を調べる ----------


def block_pos(name):
    """積み木の中心の位置 [x, y, z]"""
    return tonp(blocks[name].get_pos())


def is_on(name, target):
    """name が target の上に載っているか"""
    a, b = block_pos(name), block_pos(target)
    return bool(np.linalg.norm(a[:2] - b[:2]) < BLOCK / 2 and abs(a[2] - b[2] - BLOCK) < 0.01)


def held_block():
    """手に持っている積み木の名前(なければ None)"""
    if not gripper_closed:
        return None
    grip = tonp(hand.get_pos()) - np.array([0, 0, HAND_OFFSET])  # 指で挟んでいる場所
    name = min(blocks, key=lambda n: np.linalg.norm(block_pos(n) - grip))
    return name if np.linalg.norm(block_pos(name) - grip) < BLOCK else None


def current_state():
    """今の状態を、安全検査で使う辞書にする"""
    holding = held_block()
    on = {}
    for name in blocks:
        below = [other for other in blocks if other != name and is_on(name, other)]
        on[name] = None if name == holding else (below[0] if below else "floor")
    return {"holding": holding, "on": on}


def describe_state():
    """今の状態を、LLMに渡す文章にする"""
    lines = []
    for name in blocks:
        x, y, z = block_pos(name)
        lines.append(f"{name}: x={x:.2f}, y={y:.2f}, z={z:.2f}")
    lines.append(f"手に持っている積み木: {held_block() or 'なし'}")
    return "\n".join(lines)
