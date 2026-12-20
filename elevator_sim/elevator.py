"""A single elevator: state machine + LOOK run logic + arrival-time estimate.

The elevator only decides how to run (which direction, where to stop);
which elevator takes which call is decided by the schedulers, so the two are independent.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict, List, Optional, Set, Tuple

from .models import Direction, HallCall, Passenger

EPS = 1e-6


class ElevatorState(Enum):
    IDLE = "idle"
    MOVING = "moving"
    DOORS_OPEN = "doors open"


@dataclass
class ElevatorConfig:
    speed: float = 1.5       # floors / second
    door_time: float = 2.5   # base time to open and close the doors (s)
    board_time: float = 0.5  # boarding / alighting time per passenger (s)


# called when the doors open: (elevator, direction served) -> passengers moved
DoorHandler = Callable[["Elevator", Direction], int]


class Elevator:
    def __init__(self, eid: int, num_floors: int, config: ElevatorConfig, start_floor: int = 0):
        self.id = eid
        self.num_floors = num_floors
        self.config = config
        self.position: float = float(start_floor)
        self.direction = Direction.IDLE
        self.state = ElevatorState.IDLE
        self.car_calls: Set[int] = set()                 # floors pressed inside the car
        self.hall_calls: Dict[int, Set[Direction]] = {}  # assigned hall calls
        self.passengers: List[Passenger] = []            # only used to simulate alighting; no capacity limit
        self.door_timer = 0.0
        self.distance_travelled = 0.0
        self.stops_made = 0
        self.zone: Optional[Tuple[int, int]] = None      # used by the zoning algorithm (inclusive)

    # ------------------------------------------------------------------ queries
    @property
    def name(self) -> str:
        return f"E{self.id + 1}"

    @property
    def floor(self) -> int:
        return int(round(self.position))

    def stop_floors(self) -> Set[int]:
        return self.car_calls | set(self.hall_calls)

    def has_stops_beyond(self, floor: float, direction: Direction) -> bool:
        if direction is Direction.UP:
            return any(s > floor + EPS for s in self.stop_floors())
        if direction is Direction.DOWN:
            return any(s < floor - EPS for s in self.stop_floors())
        return False

    def should_stop_at(self, floor: int) -> bool:
        """LOOK rule: always stop for car buttons; stop for calls in the travel direction; opposite calls only at the turning point."""
        if floor in self.car_calls:
            return True
        dirs = self.hall_calls.get(floor)
        if not dirs:
            return False
        d = self.direction
        if d is Direction.IDLE or d in dirs:
            return True
        return not self.has_stops_beyond(floor, d)

    # ------------------------------------------------------------------ commands
    def assign_hall_call(self, call: HallCall) -> None:
        self.hall_calls.setdefault(call.floor, set()).add(call.direction)

    def cancel_hall_call(self, call: HallCall) -> None:
        dirs = self.hall_calls.get(call.floor)
        if dirs is not None:
            dirs.discard(call.direction)
            if not dirs:
                del self.hall_calls[call.floor]

    def press_button(self, floor: int) -> None:
        self.car_calls.add(floor)

    # ------------------------------------------------------------------ simulation
    def step(self, dt: float, on_doors_open: DoorHandler) -> None:
        if self.state is ElevatorState.DOORS_OPEN:
            self.door_timer -= dt
            if self.door_timer <= 0:
                self.door_timer = 0.0
                self.state = ElevatorState.IDLE
            return
        if self.state is ElevatorState.IDLE:
            self._decide(on_doors_open)
        if self.state is ElevatorState.MOVING:
            self._move(dt, on_doors_open)

    def _decide(self, on_doors_open: DoorHandler) -> None:
        f = self.floor
        if self.should_stop_at(f):
            self._open_doors(on_doors_open)
            return
        stops = self.stop_floors()
        above = [s for s in stops if s > f]
        below = [s for s in stops if s < f]
        if self.direction is Direction.UP and above:
            d = Direction.UP
        elif self.direction is Direction.DOWN and below:
            d = Direction.DOWN
        elif above and below:
            d = Direction.UP if min(above) - f <= f - max(below) else Direction.DOWN
        elif above:
            d = Direction.UP
        elif below:
            d = Direction.DOWN
        else:
            d = Direction.IDLE
        self.direction = d
        self.state = ElevatorState.MOVING if d is not Direction.IDLE else ElevatorState.IDLE

    def _move(self, dt: float, on_doors_open: DoorHandler) -> None:
        sign = self.direction.value
        if sign == 0:
            self.state = ElevatorState.IDLE
            return
        nf = math.floor(self.position + EPS) + 1 if sign > 0 else math.ceil(self.position - EPS) - 1
        if not 0 <= nf < self.num_floors:  # safety guard
            self.position = float(min(max(self.floor, 0), self.num_floors - 1))
            self.direction = Direction.IDLE
            self.state = ElevatorState.IDLE
            return
        travel = self.config.speed * dt
        dist = abs(nf - self.position)
        if dist <= travel + EPS:
            stop = self.should_stop_at(nf)
            if stop or not self.has_stops_beyond(nf, self.direction):
                self.position = float(nf)
                self.distance_travelled += dist
                if stop:
                    self._open_doors(on_doors_open)
                else:
                    self.state = ElevatorState.IDLE
                return
        self.position += sign * travel
        self.distance_travelled += travel

    def _service_direction(self, f: int) -> Direction:
        dirs = self.hall_calls.get(f, set())
        d = self.direction
        if d is not Direction.IDLE and (d in dirs or self.has_stops_beyond(f, d)):
            return d
        if dirs:
            if d.opposite in dirs:
                return d.opposite
            return Direction.UP if Direction.UP in dirs else Direction.DOWN
        return d

    def _open_doors(self, on_doors_open: DoorHandler) -> None:
        f = self.floor
        self.position = float(f)
        serve = self._service_direction(f)
        self.car_calls.discard(f)
        if serve is not Direction.IDLE:
            self.cancel_hall_call(HallCall(f, serve))
        self.direction = serve
        self.state = ElevatorState.DOORS_OPEN
        self.stops_made += 1
        moved = on_doors_open(self, serve)
        self.door_timer = self.config.door_time + self.config.board_time * moved

    # ------------------------------------------------------------------ estimate
    def estimate_time_to(self, floor: int, direction: Direction) -> float:
        """Seconds to reach (floor, direction) along the LOOK route; used by the schedulers."""
        cfg = self.config
        pos = self.position
        stops = self.stop_floors() - {floor}
        d = self.direction
        stop_cost = cfg.door_time + cfg.board_time
        base = self.door_timer if self.state is ElevatorState.DOORS_OPEN else 0.0
        if d is Direction.IDLE or not stops:
            return base + abs(pos - floor) / cfg.speed

        s = d.value
        ahead = (floor - pos) * s >= -EPS
        beyond = [x for x in stops if (x - pos) * s > EPS]
        extreme = max if s > 0 else min
        if direction is d and ahead:
            # on the way: arrives directly
            dist = abs(floor - pos)
            n_stops = sum(1 for x in stops if (x - pos) * s > EPS and (floor - x) * s > EPS)
        elif direction is d.opposite:
            # opposite direction: run to the turning point, then come back
            turn = extreme(beyond + [pos] + ([floor] if ahead else []))
            dist = abs(turn - pos) + abs(turn - floor)
            n_stops = sum(1 for x in stops if (x - floor) * s > EPS or (x - pos) * s > EPS)
        else:
            # same direction but already passed: two turns needed
            turn1 = extreme(beyond + [pos])
            turn2 = (min if s > 0 else max)(list(stops) + [floor])
            dist = abs(turn1 - pos) + abs(turn1 - turn2) + abs(floor - turn2)
            n_stops = len(stops)
        return base + dist / cfg.speed + n_stops * stop_cost
