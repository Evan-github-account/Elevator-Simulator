"""Basic data model: direction, passenger, hall call."""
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
    """A hall call button outside the elevator (floor + direction)."""
    floor: int
    direction: Direction

    def __str__(self) -> str:
        return f"{self.floor + 1}F{self.direction.symbol}"


_passenger_ids = itertools.count(1)


@dataclass
class Passenger:
    """A passenger presses only up / down at the floor and picks a random destination inside the car
    (destination is None until boarding)."""
    origin: int
    direction: Direction
    spawn_time: float
    choice: float = 0.5   # random number [0, 1) used to pick the floor on boarding; drawn at creation so passengers behave the same for every algorithm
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
