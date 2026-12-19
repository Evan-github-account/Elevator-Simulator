from __future__ import annotations

from typing import List

from ..elevator import Elevator
from ..models import Direction, HallCall
from .base import Scheduler


class NearestCarScheduler(Scheduler):
    key = "nearest"
    label = "最近電梯 (Nearest Car)"
    description = ("經典 Figure-of-Suitability：同向且朝呼叫前進的電梯分數最高，"
                   "反向接近次之，遠離中的電梯分數最低。")

    def suitability(self, e: Elevator, call: HallCall, num_floors: int) -> float:
        n = num_floors - 1
        d = abs(e.position - call.floor)
        if e.direction is Direction.IDLE or not e.stop_floors():
            fs = n + 1 - d
        else:
            towards = (call.floor - e.position) * e.direction.value >= 0
            if towards and call.direction is e.direction:
                fs = n + 2 - d
            elif towards:
                fs = n + 1 - d
            else:
                fs = 1
        return fs

    def select(self, call: HallCall, candidates: List[Elevator], building) -> Elevator:
        # 同分時選待辦樓層較少的電梯
        return max(candidates,
                   key=lambda e: (self.suitability(e, call, building.num_floors),
                                  -len(e.stop_floors()), -e.id))
