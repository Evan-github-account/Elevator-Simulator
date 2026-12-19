"""排程演算法介面（Strategy Pattern）。

新增演算法步驟：
  1. 繼承 Scheduler，設定 key / label / description
  2. 實作 select()：從候選電梯挑一台負責這個樓層呼叫
  3. （選用）覆寫 reset() 做初始化、on_tick() 做動態改派
  4. 在 schedulers/__init__.py 的 SCHEDULERS 註冊
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List

from ..elevator import Elevator
from ..models import HallCall

if TYPE_CHECKING:
    from ..building import Building


class Scheduler(ABC):
    key: str = "base"
    label: str = "Base"
    description: str = ""

    def reset(self, building: "Building") -> None:
        """建立 / 切換演算法時呼叫。"""

    @abstractmethod
    def select(self, call: HallCall, candidates: List[Elevator], building: "Building") -> Elevator:
        """決定由哪台電梯服務此呼叫。"""

    def on_tick(self, building: "Building", dt: float) -> None:
        """每個模擬子步呼叫，可用於動態改派。"""

    # 共用工具 -------------------------------------------------------------
    @staticmethod
    def eta_cost(e: Elevator, call: HallCall) -> float:
        return e.estimate_time_to(call.floor, call.direction)
