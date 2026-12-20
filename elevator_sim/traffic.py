"""Passenger generator (Poisson arrivals).

A new passenger only decides the floor and whether to press up or down;
inside the car pick_destination() presses a random floor in that direction.
"""
from __future__ import annotations

import math
import random
from enum import Enum
from typing import TYPE_CHECKING, Optional, Tuple

from .models import Direction

if TYPE_CHECKING:
    from .building import Building


class TrafficPattern(Enum):
    UNIFORM = "Uniform (random floors)"
    UP_PEAK = "Up peak (lobby → upper floors)"
    DOWN_PEAK = "Down peak (upper floors → lobby)"
    LUNCH = "Lunch (both ways)"

    @classmethod
    def from_label(cls, label: str) -> "TrafficPattern":
        for p in cls:
            if p.value == label or p.name == label:
                return p
        raise ValueError(label)


def pick_destination(pattern: Optional[TrafficPattern], origin: int, direction: Direction,
                     u: float, num_floors: int) -> int:
    """The random floor a passenger presses inside the car (always in the direction they pressed)."""
    if direction is Direction.UP:
        floors = list(range(origin + 1, num_floors))
    else:
        floors = list(range(origin - 1, -1, -1))
    # at peak times most people going down go to the lobby
    if (direction is Direction.DOWN and pattern in (TrafficPattern.DOWN_PEAK, TrafficPattern.LUNCH)):
        if u < 0.85:
            return 0
        u = (u - 0.85) / 0.15
    return floors[min(int(u * len(floors)), len(floors) - 1)]


class TrafficGenerator:
    def __init__(self, pattern: TrafficPattern = TrafficPattern.UNIFORM,
                 rate_per_min: float = 10.0, seed: Optional[int] = None):
        self.pattern = pattern
        self.rate_per_min = rate_per_min
        self.rng = random.Random(seed)

    def update(self, building: "Building", dt: float) -> None:
        lam = max(self.rate_per_min, 0.0) / 60.0 * dt
        for _ in range(self._poisson(lam)):
            origin, direction = self.sample(building.num_floors)
            building.add_passenger(origin, direction, choice=self.rng.random())

    def _poisson(self, lam: float) -> int:
        if lam <= 0:
            return 0
        limit, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= limit:
                return k
            k += 1

    def sample(self, n: int) -> Tuple[int, Direction]:
        """Return (floor the passenger appears on, direction pressed)."""
        r = self.rng.random()
        if self.pattern is TrafficPattern.UP_PEAK and r < 0.85:
            return 0, Direction.UP
        if self.pattern is TrafficPattern.DOWN_PEAK and r < 0.85:
            return self.rng.randrange(1, n), Direction.DOWN
        if self.pattern is TrafficPattern.LUNCH:
            if r < 0.45:
                return self.rng.randrange(1, n), Direction.DOWN
            if r < 0.90:
                return 0, Direction.UP
        # uniform: the chance of each direction is proportional to the floors above / below
        o = self.rng.randrange(n)
        return o, (Direction.UP if self.rng.randrange(n - 1) >= o else Direction.DOWN)
