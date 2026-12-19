"""乘客流量產生器（Poisson 到達）。

乘客出現時只決定「在哪層、按上還是下」；
進電梯後才由 pick_destination() 隨機按一個該方向的樓層。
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
    UNIFORM = "均勻 (樓層間隨機)"
    UP_PEAK = "上班尖峰 (大廳→樓上)"
    DOWN_PEAK = "下班尖峰 (樓上→大廳)"
    LUNCH = "午餐時段 (雙向)"

    @classmethod
    def from_label(cls, label: str) -> "TrafficPattern":
        for p in cls:
            if p.value == label or p.name == label:
                return p
        raise ValueError(label)


def pick_destination(pattern: Optional[TrafficPattern], origin: int, direction: Direction,
                     u: float, num_floors: int) -> int:
    """乘客進入車廂後隨機按的樓層（一定與所按的方向一致）。"""
    if direction is Direction.UP:
        floors = list(range(origin + 1, num_floors))
    else:
        floors = list(range(origin - 1, -1, -1))
    # 尖峰時段往下的人大多是去大廳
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
        """回傳 (出現樓層, 按的方向)。"""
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
        # 均勻：方向機率與上下方樓層數成正比
        o = self.rng.randrange(n)
        return o, (Direction.UP if self.rng.randrange(n - 1) >= o else Direction.DOWN)
