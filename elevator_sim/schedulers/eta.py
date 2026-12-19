from __future__ import annotations

from typing import List

from ..elevator import Elevator, ElevatorState
from ..models import HallCall
from .base import Scheduler


class ETAScheduler(Scheduler):
    key = "eta"
    label = "最短預估時間 (ETA)"
    description = ("模擬每台電梯沿 LOOK 路徑到達呼叫樓層的時間（含中途停靠），"
                   "選最小者；並每秒重新評估，若有明顯更快的電梯就動態改派。")

    reassign_interval = 1.0   # 秒
    reassign_margin = 4.0     # 至少快這麼多秒才改派，避免來回震盪

    def reset(self, building) -> None:
        self._acc = 0.0

    def select(self, call: HallCall, candidates: List[Elevator], building) -> Elevator:
        return min(candidates, key=lambda e: (self.eta_cost(e, call), e.id))

    def on_tick(self, building, dt: float) -> None:
        self._acc += dt
        if self._acc < self.reassign_interval:
            return
        self._acc = 0.0
        for call, owner in list(building.hall_calls.items()):
            if owner.state is ElevatorState.DOORS_OPEN and owner.floor == call.floor:
                continue
            current = self.eta_cost(owner, call)
            best = min(building.elevators, key=lambda e: (self.eta_cost(e, call), e.id))
            if best is not owner and self.eta_cost(best, call) + self.reassign_margin < current:
                building.reassign(call, best)
