"""Genesisのシーンと、ロボットアームの基本動作"""

from contextlib import contextmanager

import genesis as gs
import numpy as np
import torch

from block_stacking.config import BLOCK, COLOR, DT, HAND_OFFSET, START, VIDEO_FPS, VIDEO_SIZE
from block_stacking.safety import State

ARM_DOFS = np.arange(7)  # 腕の7関節
FINGER_DOFS = np.arange(7, 9)  # 指2本
HOME = np.array([0, -0.785, 0, -2.356, 0, 1.571, 0.785, 0.04, 0.04])  # 最初の関節角
DOWN = np.array([0, 1, 0, 0])  # 手先を真下に向ける姿勢(クォータニオン)
FINGER_OPEN = np.array([0.04, 0.04])  # 開いた指の位置 [m]
FINGER_FORCE = np.array([-1.0, -1.0])  # 掴むときに指を閉じる力 [N]

# PD制御のゲインと、関節ごとの力の上限
KP = np.array([4500, 4500, 3500, 3500, 2000, 2000, 2000, 100, 100])
KV = np.array([450, 450, 350, 350, 200, 200, 200, 10, 10])
FORCE_LIMIT = np.array([87, 87, 87, 87, 12, 12, 12, 100, 100])


def to_numpy(x) -> np.ndarray:
    """GenesisのTensorをnumpy配列に変換する"""
    return x.cpu().numpy() if hasattr(x, "cpu") else np.asarray(x)


class Simulation:
    """積み木3個とFranka Pandaのシーン。1つのプロセスで1つだけ作る"""

    def __init__(self):
        gs.init(backend=gs.gpu if torch.cuda.is_available() else gs.cpu, logging_level="warning")

        self.scene = gs.Scene(sim_options=gs.options.SimOptions(dt=DT), show_viewer=False)
        self.scene.add_entity(gs.morphs.Plane())
        self.blocks = {
            name: self.scene.add_entity(
                gs.morphs.Box(size=(BLOCK, BLOCK, BLOCK), pos=(x, y, BLOCK / 2)),
                surface=gs.surfaces.Default(color=COLOR[name]),
            )
            for name, (x, y) in START.items()
        }
        self.franka = self.scene.add_entity(gs.morphs.MJCF(file="xml/franka_emika_panda/panda.xml"))
        self.camera = self.scene.add_camera(
            res=VIDEO_SIZE, pos=(1.8, -1.2, 1.0), lookat=(0.4, 0, 0.25), fov=37, GUI=False
        )
        self.scene.build()

        self.franka.set_dofs_kp(KP)
        self.franka.set_dofs_kv(KV)
        self.franka.set_dofs_force_range(-FORCE_LIMIT, FORCE_LIMIT)
        self.hand = self.franka.get_link("hand")
        self.gripper_closed = False
        self.reset()

    def reset(self):
        """積み木とアームを最初の状態に戻す"""
        self.gripper_closed = False
        self.franka.set_dofs_position(HOME)
        self.franka.control_dofs_position(HOME)
        for name, (x, y) in START.items():
            self.blocks[name].set_pos(np.array([x, y, BLOCK / 2]))
            self.blocks[name].set_quat(np.array([1, 0, 0, 0]))
            self.blocks[name].zero_all_dofs_velocity()
        self.wait(20)

    # --- 基本動作 ---

    def _step(self):
        """指の状態を保ったまま、1ステップ進める"""
        if self.gripper_closed:
            self.franka.control_dofs_force(FINGER_FORCE, FINGER_DOFS)  # 閉じる方向に力をかけ続ける
        else:
            self.franka.control_dofs_position(FINGER_OPEN, FINGER_DOFS)  # 開いた位置を保つ
        self.scene.step()

    def wait(self, steps: int):
        for _ in range(steps):
            self._step()

    def move_to(self, pos, steps: int = 100):
        """手先を真下に向けたまま pos へ動かす。IKで目標の関節角を求め、少しずつ近づける"""
        q_start = to_numpy(self.franka.get_dofs_position())
        q_goal = to_numpy(self.franka.inverse_kinematics(link=self.hand, pos=np.array(pos), quat=DOWN))
        for i in range(1, steps + 1):
            q = q_start + (q_goal - q_start) * i / steps
            self.franka.control_dofs_position(q[:7], ARM_DOFS)
            self._step()
        self.wait(30)

    def grasp(self):
        """指を閉じて掴む"""
        self.gripper_closed = True
        self.wait(60)

    def release(self):
        """指を開いて離す"""
        self.gripper_closed = False
        self.wait(50)

    # --- 状態を調べる ---

    def block_pos(self, name: str) -> np.ndarray:
        """積み木の中心の位置 [x, y, z]"""
        return to_numpy(self.blocks[name].get_pos())

    def hand_pos(self) -> np.ndarray:
        return to_numpy(self.hand.get_pos())

    def is_on(self, name: str, target: str) -> bool:
        """name が target の上に載っているか"""
        a, b = self.block_pos(name), self.block_pos(target)
        return bool(np.linalg.norm(a[:2] - b[:2]) < BLOCK / 2 and abs(a[2] - b[2] - BLOCK) < 0.01)

    def held_block(self) -> str | None:
        """手に持っている積み木の名前(なければ None)"""
        if not self.gripper_closed:
            return None
        grip = self.hand_pos() - np.array([0, 0, HAND_OFFSET])  # 指で挟んでいる場所
        distance = {name: np.linalg.norm(self.block_pos(name) - grip) for name in self.blocks}
        nearest = min(distance, key=distance.get)
        return nearest if distance[nearest] < BLOCK else None

    def state(self) -> State:
        """今の状態を、安全検査で使う形にする"""
        holding = self.held_block()
        on = {}
        for name in self.blocks:
            below = [other for other in self.blocks if other != name and self.is_on(name, other)]
            on[name] = None if name == holding else (below[0] if below else "floor")
        return {"holding": holding, "on": on}

    def describe(self) -> str:
        """今の状態を、LLMに渡す文章にする"""
        lines = []
        for name in self.blocks:
            x, y, z = self.block_pos(name)
            lines.append(f"{name}: x={x:.2f}, y={y:.2f}, z={z:.2f}")
        lines.append(f"手に持っている積み木: {self.held_block() or 'なし'}")
        return "\n".join(lines)

    # --- 撮影 ---

    @contextmanager
    def record(self, path):
        """with の中の動きを動画に保存する"""
        self.camera.start_recording(save_to_filename=str(path), fps=VIDEO_FPS)
        try:
            yield
        finally:
            self.camera.stop_recording()
