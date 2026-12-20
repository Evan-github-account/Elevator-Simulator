from __future__ import annotations

from typing import List

from ..elevator import Elevator, ElevatorState
from ..models import HallCall
from .base import Scheduler


class ETAScheduler(Scheduler):
    key = "eta"
    label = "Shortest ETA"
    description = ("Simulates each elevator's arrival time at the calling floor along its LOOK route "
                   "(including stops on the way) and picks the smallest; re-evaluates every second "
                   "and reassigns the call if another elevator is clearly faster.")

    reassign_interval = 1.0   # seconds
    reassign_margin = 4.0     # reassign only if at least this many seconds faster, to avoid flip-flopping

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
