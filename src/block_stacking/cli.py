"""コマンドラインから実行する入口"""

import argparse
from contextlib import nullcontext
from pathlib import Path


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="block-stacking", description="言葉の指示で積み木を動かす")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="言葉の指示を順番に実行する(APIキーが必要)")
    run.add_argument("text", nargs="+", help='指示。例: "赤を青の上に置いて"')
    run.add_argument("--video", type=Path, help="動きを保存する mp4 ファイル")

    plan = commands.add_parser("plan", help="JSONファイルの手順を検査して実行する(APIキーは不要)")
    plan.add_argument("file", type=Path, help="例: examples/stack_three.json")
    plan.add_argument("--video", type=Path, help="動きを保存する mp4 ファイル")

    demo = commands.add_parser("demo", help="字幕付きのデモ動画を作る(APIキーが必要)")
    demo.add_argument("--output", type=Path, default=Path("outputs/demo.mp4"))
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    # 読み込みに時間がかかるので、--help や引数の間違いでは読み込まない
    from block_stacking.command import run_if_safe, safe_command
    from block_stacking.demo import make_demo
    from block_stacking.llm import GeminiPlanner
    from block_stacking.plan import Plan
    from block_stacking.simulation import Simulation

    # ファイルやAPIキーの問題は、シーンを作る前に見つける
    if args.command == "plan":
        plan = Plan.model_validate_json(args.file.read_text(encoding="utf-8"))
    else:
        planner = GeminiPlanner()

    sim = Simulation()

    if args.command == "demo":
        seconds = make_demo(sim, planner, args.output)
        print(f"保存しました: {args.output}({seconds:.0f} 秒)")
        return

    if args.video:
        args.video.parent.mkdir(parents=True, exist_ok=True)
    with sim.record(args.video) if args.video else nullcontext():
        if args.command == "plan":
            run_if_safe(sim, plan)
        else:
            for text in args.text:
                safe_command(sim, planner, text)

    print("最後の状態:")
    print(sim.describe())
    if args.video:
        print(f"保存しました: {args.video}")
