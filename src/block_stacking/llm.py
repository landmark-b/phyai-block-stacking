"""言葉の指示を、Geminiで手順(JSON)に変換する"""

import os

from google import genai

from block_stacking.config import LLM_MODEL
from block_stacking.plan import Plan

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


class GeminiPlanner:
    """言葉の指示と今の状態から Plan を作る"""

    def __init__(self, model: str = LLM_MODEL):
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("環境変数 GEMINI_API_KEY に Gemini の APIキーを設定してください")
        self.client = genai.Client(api_key=api_key)
        self.model = model

    def __call__(self, instruction: str, state_text: str) -> Plan:
        result = self.client.interactions.create(
            model=self.model,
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
