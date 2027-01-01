"""LLMとロボットの間で受け渡す「手順」の形"""

from typing import Literal

from pydantic import BaseModel

BlockName = Literal["red", "blue", "green"]


class Step(BaseModel):
    """手順1つ。pick と place_on は block を、place は x と y を使う"""

    action: Literal["pick", "place_on", "place"]
    block: BlockName | None = None
    x: float | None = None
    y: float | None = None

    def __str__(self):
        if self.action == "place":
            return f"place({self.x}, {self.y})"
        return f"{self.action}({self.block})"


class Plan(BaseModel):
    """手順の全体。実行できない指示のときは steps が空で、理由が message に入る"""

    message: str
    steps: list[Step]
