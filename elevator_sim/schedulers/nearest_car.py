from __future__ import annotations

from typing import List

from ..elevator import Elevator
from ..models import Direction, HallCall
from .base import Scheduler


class NearestCarScheduler(Scheduler):
    key = "nearest"
    label = "Nearest car"
    description = ("Classic figure of suitability: an elevator moving towards the call in the same "
                   "direction scores highest, one approaching in the opposite direction next, "
                   "and one moving away lowest.")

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
        # on a tie, prefer the elevator with fewer pending stops
        return max(candidates,
                   key=lambda e: (self.suitability(e, call, building.num_floors),
                                  -len(e.stop_floors()), -e.id))
