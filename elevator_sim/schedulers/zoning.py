from __future__ import annotations

from typing import List

from ..elevator import Elevator
from ..models import HallCall
from .base import Scheduler


class ZoningScheduler(Scheduler):
    key = "zoning"
    label = "分區服務 (Zoning)"
    description = ("把 2F 以上樓層平均切成區段，每台電梯負責一區；大廳 (1F) 由所有電梯共用。"
                   "區內以 ETA 挑選。")

    def reset(self, building) -> None:
        elevators = building.elevators
        upper = building.num_floors - 1
        m = len(elevators)
        for i, e in enumerate(elevators):
            lo = 1 + (upper * i) // m
            hi = (upper * (i + 1)) // m
            e.zone = (lo, max(lo, hi)) if upper > 0 else (0, 0)

    def in_zone(self, e: Elevator, floor: int) -> bool:
        return floor == 0 or (e.zone is not None and e.zone[0] <= floor <= e.zone[1])

    def select(self, call: HallCall, candidates: List[Elevator], building) -> Elevator:
        pool = [e for e in candidates if self.in_zone(e, call.floor)]
        if not pool:
            pool = candidates
        return min(pool, key=lambda e: (self.eta_cost(e, call), e.id))
