"""手順の安全検査。ロボットを動かさずに、状態を頭の中で進めながら調べる。

state は、今の状態を表す辞書:
    {"holding": None,                                          # 手に持っている積み木。なければ None
     "on": {"red": "blue", "blue": "floor", "green": "floor"}}  # 何の上にあるか。手の中なら None
"""

# 床に置いてよい範囲 [m](境目の6か所で、置いたときのずれが約5mm以内だった範囲)
X_RANGE = (0.3, 0.7)
Y_RANGE = (-0.3, 0.3)


def block_above(state, name):
    """name の上に載っている積み木の名前(なければ None)"""
    for other, below in state["on"].items():
        if below == name:
            return other
    return None


def apply_step(state, step):
    """手順を1つ実行し終えたときの状態を計算する(元の state は変えない)"""
    new = {"holding": state["holding"], "on": dict(state["on"])}
    if step.action == "pick":
        new["holding"] = step.block
        new["on"][step.block] = None  # 手の中にあるので、何の上でもない
    else:
        name = new["holding"]  # 置くのは、今持っている積み木
        new["holding"] = None
        new["on"][name] = step.block if step.action == "place_on" else "floor"
    return new


def check_step(state, step):
    """問題があれば理由(文字列)、なければ None を返す"""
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


def check_plan(plan, state):
    """問題があれば (手順の番号, 理由)、なければ None を返す"""
    for i, step in enumerate(plan.steps, 1):
        reason = check_step(state, step)
        if reason:
            return (i, reason)
        state = apply_step(state, step)
    return None
