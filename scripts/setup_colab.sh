#!/usr/bin/env bash
# Google Colab / Ubuntu に必要なものを入れる(画面なしの描画、日本語フォント、Pythonのライブラリ)
set -euo pipefail
cd "$(dirname "$0")/.."

SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi
$SUDO apt-get -qq update
$SUDO apt-get -qq install -y libegl1 libgl1 libegl-mesa0 libgl1-mesa-dri fonts-noto-cjk > /dev/null
python3 -m pip -q install -r requirements.txt
