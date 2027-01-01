# phyai-block-stacking

言葉で指示すると、ロボットアームが積み木を掴んで並べる・積む。物理シミュレーター [Genesis](https://github.com/Genesis-Embodied-AI/Genesis) 上で動く Physical AI のプロジェクトです。

- ロボット: Franka Emika Panda(7関節アーム+2指グリッパー)
- 実行環境: Google Colab(T4 GPU)
- 主な技術: IK(逆運動学)、PD制御・力制御、LLMによる指示の解釈、実行前の安全検査

## 仕組み

```
「赤を青の上に置いて」
   │  llm.py         Gemini が手順(JSON)に変換する
   ▼
pick(red) → place_on(blue)
   │  safety.py      手順を最後まで検査する。問題があれば、ロボットは1歩も動かない
   ▼
   │  skills.py      手順を「掴む・置く・積む」の動きに直す
   ▼
   │  simulation.py  IKで関節角を求め、PD制御で腕を、力制御で指を動かす
   ▼
積み木が動く
```

LLMが決めるのは「何をどの順番でするか」だけです。LLMがいつも正しい手順を出すとは限らないので、動かす前に必ずコードで検査します。

| 検査すること | 止める例 |
|---|---|
| 置く場所が範囲内か(x: 0.3〜0.7 m、y: ±0.3 m) | 赤を `x=1.5` に置く |
| 掴む積み木の上に、何も載っていないか | 赤が載っている青を掴む |
| 手の状態が合っているか | 何も持たずに置く、持ったまま別の積み木を掴む |

## 動かし方

### Google Colab(おすすめ)

[colab/run_demo.ipynb を開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/colab/run_demo.ipynb) → ランタイムのタイプで **T4 GPU** を選ぶ → 上から順に実行する

### Ubuntu

Python 3.12 以上が必要です。GPUがなくても動きますが、時間がかかります。

```bash
git clone https://github.com/landmark-b/phyai-block-stacking.git
cd phyai-block-stacking
python3 -m venv .venv && source .venv/bin/activate
bash scripts/setup_colab.sh   # 描画用ライブラリ・日本語フォント(apt)と、このパッケージを入れる
```

### コマンド

```bash
# 手順のJSONを検査して実行する(APIキーは不要)
python -m block_stacking plan examples/stack_three.json --video outputs/stack_three.mp4
python -m block_stacking plan examples/out_of_reach.json     # 検査で止まる例

# 言葉の指示で動かす(Gemini の APIキーが必要)
export GEMINI_API_KEY=...
python -m block_stacking run "赤を青の上に置いて" "その上に緑も積んで" --video outputs/command.mp4

# 字幕付きのデモ動画を作る(Gemini の APIキーが必要)
python -m block_stacking demo --output outputs/demo.mp4
```

### テスト

```bash
pytest -m "not simulation"   # 安全検査だけ(1秒以内)
pytest                       # ロボットを実際に動かすテストも含む(CPUで約2分)
```

## 構成

```
src/block_stacking/
  config.py       寸法・範囲・モデル名などの定数
  plan.py         手順(JSON)の形
  llm.py          言葉の指示 → 手順(Gemini)
  safety.py       手順の安全検査
  simulation.py   Genesisのシーンと、アームの基本動作
  skills.py       掴む・置く・積む、手順の実行
  command.py      指示 → 手順 → 検査 → 実行 をつなぐ
  demo.py         字幕付きデモ動画
  cli.py          コマンドの入口
tests/            テスト
examples/         手順のJSONの例
colab/            Colabから実行するためのノートブック
scripts/          環境の準備
notebooks/        教材のノートブック
docs/             学習ログ
```

## 今の限界

- 積み木の位置は、カメラではなくシミュレーターから正解の値を受け取っています
- 掴み損ねたことには気づきません。検査は「掴めば必ず持っている」と考えて先に進みます
- 次の手順は、まだ検査で止められません: 上に別の積み木がある積み木の上に置く、持っている積み木自身の上に置く、別の積み木がある床の場所に置く

## ノートブック(教材)

運動学とロボットシミュレーターの基礎を、手を動かしながら学べる教材です。01から順に、少しずつこのプロジェクトの機能を作っていきます。`src/` のコードは、ここで作ったものを整理した完成版です。

| # | 内容 | Colab |
|---|---|---|
| 01 | Genesis入門: 積み木を1個掴んで積み、動画に書き出す | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/01_genesis_pick_and_place.ipynb) |
| 02 | IKで手先を思いどおりに動かす(順運動学・IK・クォータニオン・可到達領域) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/02_ik_basics.ipynb) |
| 03 | 掴む・置くを関数にし、指定した積み木を指定した場所へ運ぶ・積む | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/03_pick_and_place_functions.ipynb) |
| 04 | 言葉の指示をLLM(Gemini)でJSONの手順に変換し、アームを動かす(APIキーが必要) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/04_llm_to_robot.ipynb) |
| 05 | LLMが出した手順をコードで検査し、危ない指示は動く前に止める。字幕付きのデモ動画も作る(APIキーが必要) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/05_safety_check.ipynb) |

### ノートブックの実行方法

1. 上の表の「開く」から Colab でノートブックを開く
2. 「ランタイム」→「ランタイムのタイプを変更」で **T4 GPU** を選ぶ
3. 上のセルから順に実行する(インストール後に再起動を求められたら、再起動して次のセルから)

編集した内容は、先に GitHub の Branches 画面で作業用ブランチを作り、Colab の「ファイル」→「保存」でそのブランチを選ぶと、このリポジトリに保存できます。

## 動作確認した環境

- genesis-world 1.7.0、google-genai 3.12.0、Python 3.12
- ノートブック: Google Colab(T4 GPU)
- `src/` のコード: Ubuntu 24.04(CPU、EGL による画面なしの描画)
