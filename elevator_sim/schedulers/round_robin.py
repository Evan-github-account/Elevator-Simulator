from __future__ import annotations

from typing import List

from ..elevator import Elevator
from ..models import HallCall
from .base import Scheduler


class RoundRobinScheduler(Scheduler):
    key = "round_robin"
    label = "Round robin"
    description = "Hands calls to each elevator in turn; a baseline for comparison."

    def reset(self, building) -> None:
        self._next = 0

    def select(self, call: HallCall, candidates: List[Elevator], building) -> Elevator:
        elevators = building.elevators
        n = len(elevators)
        for i in range(n):
            idx = (self._next + i) % n
            e = elevators[idx]
            if e in candidates:
                self._next = (idx + 1) % n
                return e
        return candidates[0]
