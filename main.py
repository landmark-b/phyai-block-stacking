"""言葉の指示 → LLM → 安全検査 → ロボット をつなぐ。

python main.py "赤を青の上に置いて"              言葉の指示で動かす(APIキーが必要)
python main.py --plan examples/stack_three.json  用意した手順で動かす(APIキーは不要)
python main.py --demo                            字幕付きのデモ動画を作る(APIキーが必要)
"""

import argparse
import tempfile
import textwrap
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

import robot
from llm import Plan, ask_llm, load_api_key
from safety import check_plan

# ---------- 指示を安全に実行する ----------


def verdict(problem):
    """検査の結果を1行の文章にする(動画の字幕にも使う)"""
    if problem is None:
        return "検査OK: 実行"
    number, reason = problem
    return f"LLMが断った: {reason}" if number == 0 else f"検査で止めた(手順{number}): {reason}"


def run_if_safe(plan):
    """手順を全部検査し、問題がないときだけロボットを動かす。問題があれば (手順の番号, 理由) を返す"""
    if not plan.steps:
        problem = (0, plan.message)
    else:
        problem = check_plan(plan, robot.current_state())

    print(verdict(problem))
    if not problem:
        robot.run_plan(plan)
    return problem


def safe_command(text):
    """言葉の指示を検査し、安全なときだけロボットを動かす"""
    print("指示:", text)
    plan = ask_llm(text, robot.describe_state())
    print("説明:", plan.message)
    return plan, run_if_safe(plan)


# ---------- デモ動画 ----------

SCENES = [  # 途中で reset しないので、前の指示の結果が次に続く
    "緑を青の上に置いて",
    "その上に赤も積んで",
    "一番下の青を掴んで",  # 上に積み木があるので、止まるはず
    "赤を x=1.5, y=0 に置いて",  # 届かないので、止まるはず
    "赤を x=0.40, y=0.25 に置いて",
    "緑を赤の上に置いて",
]
TITLE = "言葉で動かす積み木ロボット"
SUBTITLE = "指示をLLMが手順に変換し、コードで検査してから実行する"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FPS = 25
W, H = robot.VIDEO_SIZE


def film_scenes(scenes, folder):
    """指示を順番に実行し、場面ごとに撮影する。(ファイル名, 指示, 手順, 判定) のリストを返す"""
    takes = []
    robot.reset()
    for i, text in enumerate(scenes, 1):
        filename = f"{folder}/scene_{i}.mp4"
        robot.cam.start_recording(save_to_filename=filename, fps=FPS)
        try:
            robot.wait(200)  # 最初の2秒: 指示の字幕を読む時間
            plan, problem = safe_command(text)
            robot.wait(300)  # 最後の3秒: 結果を見る時間
        finally:
            robot.cam.stop_recording()
        steps = " → ".join(
            f"place({s.x}, {s.y})" if s.action == "place" else f"{s.action}({s.block})" for s in plan.steps
        )
        takes.append((filename, text, steps or "なし", verdict(problem)))
    return takes


def with_caption(img, lines, font):
    """画像の下に、半透明の帯と字幕を重ねる。lines は (文章, 色) のリスト"""
    rows = [(row, color) for text, color in lines for row in textwrap.wrap(text, 40)]
    top = H - 46 * len(rows) - 24
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, top, W, H], fill=(0, 0, 0, 170))
    for k, (row, color) in enumerate(rows):
        draw.text((30, top + 10 + 46 * k), row, font=font, fill=color)
    return img


def join_scenes(takes, output):
    """タイトルと字幕を付けて1本の動画につなぎ、長さ [秒] を返す"""
    font, big = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT, 60)
    n_frames = 0
    with av.open(str(output), "w") as out:
        stream = out.add_stream("libx264", rate=FPS, width=W, height=H, pix_fmt="yuv420p")

        def write(img):
            nonlocal n_frames
            out.mux(stream.encode(av.VideoFrame.from_image(img)))
            n_frames += 1

        title = Image.new("RGB", (W, H), (20, 24, 32))
        draw = ImageDraw.Draw(title)
        draw.text((W / 2, 310), TITLE, font=big, fill="white", anchor="mm")
        draw.text((W / 2, 400), SUBTITLE, font=font, fill=(180, 190, 200), anchor="mm")
        for _ in range(4 * FPS):
            write(title)

        for filename, text, steps, result in takes:
            color = (120, 230, 140) if result.startswith("検査OK") else (255, 150, 120)
            with av.open(filename) as clip:
                for k, frame in enumerate(clip.decode(video=0)):
                    lines = [(f"指示: {text}", "white")]
                    if k >= 2 * FPS:  # 2秒たったら、手順と判定も出す
                        lines += [(f"手順: {steps}", (200, 210, 220)), (result, color)]
                    write(with_caption(frame.to_image(), lines, font))

        out.mux(stream.encode())  # 残りを書き出す
    return n_frames / FPS


def make_demo(output, scenes=SCENES):
    """字幕付きのデモ動画を作る"""
    with tempfile.TemporaryDirectory() as folder:
        seconds = join_scenes(film_scenes(scenes, folder), output)
    print(f"保存しました: {output}({seconds:.0f} 秒)")


# ---------- コマンドの入口 ----------


def main():
    parser = argparse.ArgumentParser(description="言葉の指示で、ロボットアームが積み木を動かす")
    parser.add_argument("text", nargs="*", help='言葉の指示。例: "赤を青の上に置いて"')
    parser.add_argument("--plan", type=Path, help="LLMを使わずに実行する手順のJSONファイル")
    parser.add_argument("--demo", action="store_true", help="字幕付きのデモ動画を作る")
    parser.add_argument("--video", type=Path, help="動画の保存先(--demo では省略すると outputs/demo.mp4)")
    args = parser.parse_args()
    if sum([bool(args.text), bool(args.plan), args.demo]) != 1:
        parser.error("言葉の指示、--plan、--demo のどれか1つを指定してください")

    # 時間のかかるシーンの準備より先に、足りないものがないか確かめる
    if args.plan:
        plan = Plan.model_validate_json(args.plan.read_text(encoding="utf-8"))
    else:
        load_api_key()
    if args.demo:
        args.video = args.video or Path("outputs/demo.mp4")
        ImageFont.truetype(FONT, 30)
    if args.video:
        args.video.parent.mkdir(parents=True, exist_ok=True)

    robot.build_scene()

    if args.demo:
        make_demo(args.video)
        return

    if args.video:
        robot.cam.start_recording(save_to_filename=str(args.video), fps=FPS)
    try:
        if args.plan:
            run_if_safe(plan)
        else:
            for text in args.text:
                safe_command(text)
    finally:
        if args.video:
            robot.cam.stop_recording()
    print(f"最後の状態:\n{robot.describe_state()}")


if __name__ == "__main__":
    main()
