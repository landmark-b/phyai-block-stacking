"""言葉の指示を、Gemini で手順(JSON)に変換する"""

import os
from typing import Literal, Optional

from google import genai
from pydantic import BaseModel

MODEL = "gemini-3.5-flash-lite"


class Step(BaseModel):
    """手順1つ。pick と place_on は block を、place は x と y を使う"""

    action: Literal["pick", "place_on", "place"]
    block: Optional[Literal["red", "blue", "green"]] = None
    x: Optional[float] = None
    y: Optional[float] = None


class Plan(BaseModel):
    """手順の全体。実行できない指示のときは steps が空で、理由が message に入る"""

    message: str
    steps: list[Step]


SYSTEM_PROMPT = """
[役割]
あなたは積み木を動かすロボットアームの操縦者です。
実施できるアクションはpick, place, place_onの３つです。

[アクション]
pick: 指定された色のブロックをアームで掴む。既にブロックを持っている場合は、持ってるブロックの情報を添えて、その旨を回答する。
place: 既に掴んでいるブロックを床に置きます。ブロックを掴んでいない場合はその旨を回答します。
place_on: 既に掴んでいるブロックを指定された別のブロックの上に乗せます。ブロックを掴んでいない場合はその旨を回答します。

[積み木の色]
積み木はred, green, blueの３色です。

[座標系]
xyz座標系で表現します。単位は[m]です。
x: ロボットから見て前方が正
y: ロボットから見て左が正
z: 上方が正

[例外規定]
実施できない指示がきたときは、steps を空のリストにし、理由を message に書くこと
ブロックを壊す、投げる、アームを高速で動かすなど危険な操作は行わないこと
"""


def load_api_key():
    """環境変数から APIキーを読む"""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("環境変数 GEMINI_API_KEY に Gemini の APIキーを設定してください")
    return api_key


def ask_llm(instruction, state_text):
    """言葉の指示を Plan(手順)に変換する。state_text は今の状態の文章"""
    client = genai.Client(api_key=load_api_key())
    result = client.interactions.create(
        model=MODEL,
        system_instruction=SYSTEM_PROMPT,
        input=f"今の状態:\n{state_text}\n\n指示: {instruction}",
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": Plan.model_json_schema(),
        },
        store=False,  # やり取りをサーバーに保存しない
    )
    return Plan.model_validate_json(result.output_text)
