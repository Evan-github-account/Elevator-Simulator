"""Building simulation core: elevators, waiting passengers, hall-call dispatch and statistics."""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from statistics import mean
from typing import Deque, Dict, List, Optional

from .elevator import Elevator, ElevatorConfig, ElevatorState
from .models import Direction, HallCall, Passenger
from .schedulers.base import Scheduler
from .traffic import TrafficGenerator, pick_destination


@dataclass
class SimConfig:
    num_floors: int = 12
    num_elevators: int = 4
    elevator: ElevatorConfig = field(default_factory=ElevatorConfig)


class Building:
    def __init__(self, config: SimConfig, scheduler: Scheduler,
                 traffic: Optional[TrafficGenerator] = None):
        if config.num_floors < 2:
            raise ValueError("A building needs at least 2 floors")
        if config.num_elevators < 1:
            raise ValueError("A building needs at least 1 elevator")
        self.config = config
        self.num_floors = config.num_floors
        self.time = 0.0
        self.elevators: List[Elevator] = [
            Elevator(i, config.num_floors, config.elevator, start_floor=0)
            for i in range(config.num_elevators)
        ]
        self.waiting: Dict[HallCall, Deque[Passenger]] = {}
        self.hall_calls: Dict[HallCall, Elevator] = {}   # call -> assigned elevator
        self.completed: List[Passenger] = []
        self.wait_times: List[float] = []
        self.total_spawned = 0
        self.log: Deque[str] = deque(maxlen=300)
        self.log_counter = 0
        self.traffic = traffic
        self.auto_traffic = True   # False = fully manual mode: no automatic passengers
        self.scheduler = scheduler
        scheduler.reset(self)

    # ------------------------------------------------------------------ helpers
    def _log(self, msg: str) -> None:
        m, s = divmod(int(self.time), 60)
        self.log.append(f"[{m:02d}:{s:02d}] {msg}")
        self.log_counter += 1

    def waiting_count(self, call: HallCall) -> int:
        q = self.waiting.get(call)
        return len(q) if q else 0

    # ------------------------------------------------------------------ scheduling
    def set_scheduler(self, scheduler: Scheduler) -> None:
        for e in self.elevators:
            e.zone = None
        self.scheduler = scheduler
        scheduler.reset(self)
        for call, owner in list(self.hall_calls.items()):
            owner.cancel_hall_call(call)
            del self.hall_calls[call]
            self._dispatch(call)
        self._log(f"Algorithm switched → {scheduler.label}")

    def _dispatch(self, call: HallCall, exclude: Optional[Elevator] = None) -> None:
        candidates = [e for e in self.elevators if e is not exclude] or list(self.elevators)
        elev = self.scheduler.select(call, candidates, self)
        elev.assign_hall_call(call)
        self.hall_calls[call] = elev
        self._log(f"{call} assigned → {elev.name}")

    def reassign(self, call: HallCall, new: Elevator) -> None:
        old = self.hall_calls.get(call)
        if old is new or old is None:
            return
        old.cancel_hall_call(call)
        new.assign_hall_call(call)
        self.hall_calls[call] = new
        self._log(f"{call} reassigned {old.name} → {new.name}")

    # ------------------------------------------------------------------ passengers
    def _check_hall_button(self, floor: int, direction: Direction) -> None:
        if not 0 <= floor < self.num_floors:
            raise ValueError(f"Invalid floor {floor}")
        if (direction is Direction.IDLE or (direction is Direction.UP and floor == self.num_floors - 1)
                or (direction is Direction.DOWN and floor == 0)):
            raise ValueError(f"{floor + 1}F has no {direction.symbol} button")

    # ------------------------------------------------------------------ fully manual operation
    def press_hall_button(self, floor: int, direction: Direction) -> None:
        """Press ▲ / ▼ outside the elevator by hand (no simulated passenger)."""
        self._check_hall_button(floor, direction)
        for e in self.elevators:   # an elevator going this way has its doors open here -> just keep them open
            if (e.state is ElevatorState.DOORS_OPEN and e.floor == floor
                    and e.direction in (direction, Direction.IDLE)):
                e.direction = direction
                e.door_timer = max(e.door_timer, e.config.door_time)
                return
        call = HallCall(floor, direction)
        if call not in self.hall_calls:
            self._log(f"Hall button {call} pressed")
            self._dispatch(call)

    def press_car_button(self, elevator_index: int, floor: int) -> None:
        """Press a floor button inside one elevator's car by hand."""
        e = self.elevators[elevator_index]
        if not 0 <= floor < self.num_floors:
            raise ValueError(f"Invalid floor {floor}")
        if e.state is ElevatorState.DOORS_OPEN and e.floor == floor:
            e.door_timer = max(e.door_timer, e.config.door_time)   # already on this floor -> reopen the doors
            return
        if floor not in e.car_calls:
            e.press_button(floor)
            self._log(f"{e.name} car button {floor + 1}F pressed")

    # ------------------------------------------------------------------ simulated passengers
    def add_passenger(self, origin: int, direction: Direction, choice: Optional[float] = None) -> Passenger:
        """A passenger appears on floor origin and presses direction (the destination is chosen inside the car)."""
        self._check_hall_button(origin, direction)
        p = Passenger(origin, direction, self.time, random.random() if choice is None else choice)
        self.total_spawned += 1
        # an elevator going this way has its doors open here -> board at once
        for e in self.elevators:
            if (e.state is ElevatorState.DOORS_OPEN and e.floor == origin
                    and e.direction in (p.direction, Direction.IDLE)):
                e.direction = p.direction
                self._board(e, p)
                e.door_timer += e.config.board_time
                return p
        call = HallCall(origin, p.direction)
        self.waiting.setdefault(call, deque()).append(p)
        if call not in self.hall_calls:
            self._dispatch(call)
        return p

    def _board(self, e: Elevator, p: Passenger) -> None:
        p.board_time = self.time
        p.elevator_id = e.id
        # the floor is pressed at random only inside the car
        pattern = self.traffic.pattern if self.traffic is not None else None
        p.destination = pick_destination(pattern, p.origin, p.direction, p.choice, self.num_floors)
        e.passengers.append(p)
        if p.destination not in e.car_calls:
            self._log(f"{e.name} at {p.origin + 1}F: a passenger pressed {p.destination + 1}F")
        e.press_button(p.destination)
        self.wait_times.append(p.board_time - p.spawn_time)

    def _on_doors_open(self, e: Elevator, serve: Direction) -> int:
        f = e.floor
        moved = 0
        # alight
        staying = []
        for p in e.passengers:
            if p.destination == f:
                p.arrive_time = self.time
                self.completed.append(p)
                moved += 1
            else:
                staying.append(p)
        e.passengers = staying

        # no direction yet: look at which button is lit on this floor (the system knows buttons, not people)
        if serve is Direction.IDLE:
            for d in (Direction.UP, Direction.DOWN):
                if HallCall(f, d) in self.hall_calls:
                    serve = d
                    break
            if serve is Direction.IDLE:
                return moved
            e.direction = serve
            e.cancel_hall_call(HallCall(f, serve))

        # board
        call = HallCall(f, serve)
        for p in self.waiting.pop(call, ()):
            self._board(e, p)
            moved += 1
        # the call is served: turn the light off (and cancel it on another elevator it was assigned to)
        owner = self.hall_calls.pop(call, None)
        if owner is not None and owner is not e:
            owner.cancel_hall_call(call)
        return moved

    # ------------------------------------------------------------------ main loop
    def step(self, dt: float) -> None:
        max_dt = 0.5 / self.config.elevator.speed   # at most half a floor per sub-step, so no floor is skipped
        n = max(1, math.ceil(dt / max_dt))
        sub = dt / n
        for _ in range(n):
            self.time += sub
            if self.traffic is not None and self.auto_traffic:
                self.traffic.update(self, sub)
            for e in self.elevators:
                e.step(sub, self._on_doors_open)
            self.scheduler.on_tick(self, sub)

    # ------------------------------------------------------------------ statistics
    def stats(self) -> Dict[str, float]:
        rides = [p.ride_time for p in self.completed]
        journeys = [p.journey_time for p in self.completed]
        current_waits = [self.time - p.spawn_time for q in self.waiting.values() for p in q]
        waits = self.wait_times
        return {
            "time": self.time,
            "spawned": self.total_spawned,
            "completed": len(self.completed),
            "waiting": sum(len(q) for q in self.waiting.values()),
            "avg_wait": mean(waits) if waits else 0.0,
            "max_wait": max(waits + current_waits) if (waits or current_waits) else 0.0,
            "long_wait_pct": 100.0 * sum(1 for w in waits if w > 60) / len(waits) if waits else 0.0,
            "avg_ride": mean(rides) if rides else 0.0,
            "avg_journey": mean(journeys) if journeys else 0.0,
            "distance": sum(e.distance_travelled for e in self.elevators),
            "stops": sum(e.stops_made for e in self.elevators),
            "throughput": len(self.completed) / self.time * 3600 if self.time > 0 else 0.0,
        }
