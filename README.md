# phyai-block-stacking

言葉で指示すると、ロボットアームが積み木を掴んで並べる・積む。物理シミュレーター [Genesis](https://github.com/Genesis-Embodied-AI/Genesis) 上で動く Physical AI のプロジェクトです。

- ロボット: Franka Emika Panda(7関節アーム+2指グリッパー)
- 実行環境: Google Colab(T4 GPU)
- 主な技術: IK(逆運動学)、PD制御・力制御、LLMによる指示の解釈

## ノートブック

| # | 内容 | Colab |
|---|---|---|
| 01 | Genesis入門: 積み木を1個掴んで積み、動画に書き出す | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/01_genesis_pick_and_place.ipynb) |
| 02 | IKで手先を思いどおりに動かす(順運動学・IK・クォータニオン・可到達領域) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/02_ik_basics.ipynb) |
| 03 | 掴む・置くを関数にし、指定した積み木を指定した場所へ運ぶ・積む | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/03_pick_and_place_functions.ipynb) |
| 04 | 言葉の指示をLLM(Gemini)でJSONの手順に変換し、アームを動かす(APIキーが必要) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/04_llm_to_robot.ipynb) |
| 05 | LLMが出した手順をコードで検査し、危ない指示は動く前に止める。字幕付きのデモ動画も作る(APIキーが必要) | [開く](https://colab.research.google.com/github/landmark-b/phyai-block-stacking/blob/master/notebooks/05_safety_check.ipynb) |

## 実行方法

1. 上の表の「開く」から Colab でノートブックを開く
2. 「ランタイム」→「ランタイムのタイプを変更」で **T4 GPU** を選ぶ
3. 上のセルから順に実行する(インストール後に再起動を求められたら、再起動して次のセルから)

編集した内容は、先に GitHub の Branches 画面で作業用ブランチを作り、Colab の「ファイル」→「保存」でそのブランチを選ぶと、このリポジトリに保存できます。

## 動作確認した環境

- genesis-world 1.7.0(Python 3.12 以上が必要)
- Google Colab T4 GPU / CPU(EGL によるオフスクリーン描画)

## 構成

```
notebooks/   段階ごとのノートブック
docs/        学習ログ
```
