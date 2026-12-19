"""基本資料模型：方向、乘客、樓層呼叫。"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Direction(Enum):
    UP = 1
    DOWN = -1
    IDLE = 0

    @property
    def opposite(self) -> "Direction":
        if self is Direction.UP:
            return Direction.DOWN
        if self is Direction.DOWN:
            return Direction.UP
        return Direction.IDLE

    @staticmethod
    def between(src: float, dst: float) -> "Direction":
        if dst > src:
            return Direction.UP
        if dst < src:
            return Direction.DOWN
        return Direction.IDLE

    @property
    def symbol(self) -> str:
        return {Direction.UP: "▲", Direction.DOWN: "▼", Direction.IDLE: "■"}[self]


@dataclass(frozen=True)
class HallCall:
    """樓層外的呼叫按鈕（樓層 + 方向）。"""
    floor: int
    direction: Direction

    def __str__(self) -> str:
        return f"{self.floor + 1}F{self.direction.symbol}"


_passenger_ids = itertools.count(1)


@dataclass
class Passenger:
    """乘客在樓層只按上/下鍵；進入車廂後才隨機按目的樓層（destination 在上車前為 None）。"""
    origin: int
    direction: Direction
    spawn_time: float
    choice: float = 0.5   # 上車時用來隨機選樓層的亂數 [0,1)，產生時就抽好，確保演算法比較時乘客行為一致
    destination: Optional[int] = None
    id: int = field(default_factory=lambda: next(_passenger_ids))
    board_time: Optional[float] = None
    arrive_time: Optional[float] = None
    elevator_id: Optional[int] = None

    @property
    def wait_time(self) -> Optional[float]:
        return None if self.board_time is None else self.board_time - self.spawn_time

    @property
    def ride_time(self) -> Optional[float]:
        if self.board_time is None or self.arrive_time is None:
            return None
        return self.arrive_time - self.board_time

    @property
    def journey_time(self) -> Optional[float]:
        return None if self.arrive_time is None else self.arrive_time - self.spawn_time
