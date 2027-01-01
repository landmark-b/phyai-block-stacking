"""字幕付きのデモ動画を作る"""

import tempfile
import textwrap
from pathlib import Path
from typing import NamedTuple

import av
from PIL import Image, ImageDraw, ImageFont

from block_stacking.command import Planner, safe_command, verdict
from block_stacking.config import DT, VIDEO_FPS, VIDEO_SIZE
from block_stacking.simulation import Simulation

# 途中で初期状態に戻さないので、前の指示の結果が次に続く
SCENES = [
    "緑を青の上に置いて",
    "その上に赤も積んで",
    "一番下の青を掴んで",  # 上に積み木があるので、止まるはず
    "赤を x=1.5, y=0 に置いて",  # 届かないので、止まるはず
    "赤を x=0.40, y=0.25 に置いて",
    "緑を赤の上に置いて",
]

TITLE = "言葉で動かす積み木ロボット"
SUBTITLE = "指示をLLMが手順に変換し、コードで検査してから実行する"
TITLE_SECONDS = 4
READ_SECONDS = 2  # 指示の字幕だけを見せる時間
RESULT_SECONDS = 3  # 動き終わったあとに結果を見せる時間

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
WHITE, GRAY = (255, 255, 255), (200, 210, 220)
GREEN, ORANGE = (120, 230, 140), (255, 150, 120)


class Take(NamedTuple):
    """撮影した1場面"""

    path: Path
    text: str
    steps: str
    result: str
    ok: bool


def film(sim: Simulation, planner: Planner, scenes: list[str], folder: Path) -> list[Take]:
    """指示を順番に実行し、場面ごとに撮影する"""
    takes = []
    sim.reset()
    for i, text in enumerate(scenes, 1):
        path = folder / f"scene_{i}.mp4"
        with sim.record(path):
            sim.wait(round(READ_SECONDS / DT))
            plan, problem = safe_command(sim, planner, text)
            sim.wait(round(RESULT_SECONDS / DT))
        steps = " → ".join(str(step) for step in plan.steps) or "なし"
        takes.append(Take(path, text, steps, verdict(problem), problem is None))
    return takes


def title_image() -> Image.Image:
    width, height = VIDEO_SIZE
    image = Image.new("RGB", VIDEO_SIZE, (20, 24, 32))
    draw = ImageDraw.Draw(image)
    draw.text((width / 2, height / 2 - 50), TITLE, font=ImageFont.truetype(FONT, 60), fill=WHITE, anchor="mm")
    draw.text(
        (width / 2, height / 2 + 40), SUBTITLE, font=ImageFont.truetype(FONT, 30), fill=GRAY, anchor="mm"
    )
    return image


def draw_caption(image: Image.Image, lines: list[tuple[str, tuple]], font) -> Image.Image:
    """画像の下に、半透明の帯と字幕を重ねる。lines は (文章, 色) のリスト"""
    width, height = image.size
    rows = [(row, color) for text, color in lines for row in textwrap.wrap(text, 40)]
    top = height - 46 * len(rows) - 24
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rectangle([0, top, width, height], fill=(0, 0, 0, 170))
    for i, (row, color) in enumerate(rows):
        draw.text((30, top + 10 + 46 * i), row, font=font, fill=color)
    return image


def captioned_frames(takes: list[Take]):
    """タイトルと、字幕を重ねた各場面の画像を順に返す"""
    title = title_image()
    for _ in range(TITLE_SECONDS * VIDEO_FPS):
        yield title

    font = ImageFont.truetype(FONT, 30)
    for take in takes:
        instruction = [(f"指示: {take.text}", WHITE)]
        result = [(f"手順: {take.steps}", GRAY), (take.result, GREEN if take.ok else ORANGE)]
        with av.open(str(take.path)) as clip:
            for i, frame in enumerate(clip.decode(video=0)):
                lines = instruction if i < READ_SECONDS * VIDEO_FPS else instruction + result
                yield draw_caption(frame.to_image(), lines, font)


def write_video(images, path: Path) -> float:
    """画像を順に書き出して動画にし、長さ [秒] を返す"""
    count = 0
    with av.open(str(path), "w") as out:
        width, height = VIDEO_SIZE
        stream = out.add_stream("libx264", rate=VIDEO_FPS, width=width, height=height, pix_fmt="yuv420p")
        for image in images:
            out.mux(stream.encode(av.VideoFrame.from_image(image)))
            count += 1
        out.mux(stream.encode())  # 残りを書き出す
    return count / VIDEO_FPS


def make_demo(sim: Simulation, planner: Planner, output: Path, scenes: list[str] = SCENES) -> float:
    """デモ動画を作り、長さ [秒] を返す"""
    if not Path(FONT).exists():  # 長い撮影のあとで失敗しないように、先に確かめる
        raise RuntimeError("日本語フォントがありません。apt install fonts-noto-cjk を実行してください")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        takes = film(sim, planner, scenes, Path(folder))
        return write_video(captioned_frames(takes), output)
