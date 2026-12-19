"""單台電梯：狀態機 + LOOK 運行邏輯 + 到達時間估算。

電梯本身只負責「怎麼跑」（往哪個方向、在哪停），
「哪台電梯接哪個呼叫」由 schedulers 決定，兩者解耦。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict, List, Optional, Set, Tuple

from .models import Direction, HallCall, Passenger

EPS = 1e-6


class ElevatorState(Enum):
    IDLE = "待命"
    MOVING = "運行"
    DOORS_OPEN = "開門"


@dataclass
class ElevatorConfig:
    speed: float = 1.5       # 樓層 / 秒
    door_time: float = 2.5   # 每次開關門基本時間（秒）
    board_time: float = 0.5  # 每位乘客上下車時間（秒）


# 開門時呼叫的回呼：(電梯, 服務方向) -> 上下車人數
DoorHandler = Callable[["Elevator", Direction], int]


class Elevator:
    def __init__(self, eid: int, num_floors: int, config: ElevatorConfig, start_floor: int = 0):
        self.id = eid
        self.num_floors = num_floors
        self.config = config
        self.position: float = float(start_floor)
        self.direction = Direction.IDLE
        self.state = ElevatorState.IDLE
        self.car_calls: Set[int] = set()                 # 車廂內按下的樓層
        self.hall_calls: Dict[int, Set[Direction]] = {}  # 被指派的樓層呼叫
        self.passengers: List[Passenger] = []            # 僅用於模擬下車，不限人數
        self.door_timer = 0.0
        self.distance_travelled = 0.0
        self.stops_made = 0
        self.zone: Optional[Tuple[int, int]] = None      # 分區演算法使用（含頭尾）

    # ------------------------------------------------------------------ 查詢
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
        """LOOK 規則：車內按鈕必停；同向呼叫停；反向呼叫只在折返點停。"""
        if floor in self.car_calls:
            return True
        dirs = self.hall_calls.get(floor)
        if not dirs:
            return False
        d = self.direction
        if d is Direction.IDLE or d in dirs:
            return True
        return not self.has_stops_beyond(floor, d)

    # ------------------------------------------------------------------ 指令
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

    # ------------------------------------------------------------------ 模擬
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
        if not 0 <= nf < self.num_floors:  # 安全保護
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

    # ------------------------------------------------------------------ 估算
    def estimate_time_to(self, floor: int, direction: Direction) -> float:
        """依 LOOK 路徑估算抵達 (floor, direction) 所需秒數，供排程演算法使用。"""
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
            # 順路：直接到達
            dist = abs(floor - pos)
            n_stops = sum(1 for x in stops if (x - pos) * s > EPS and (floor - x) * s > EPS)
        elif direction is d.opposite:
            # 反向：跑到折返點再回頭
            turn = extreme(beyond + [pos] + ([floor] if ahead else []))
            dist = abs(turn - pos) + abs(turn - floor)
            n_stops = sum(1 for x in stops if (x - floor) * s > EPS or (x - pos) * s > EPS)
        else:
            # 同向但已經過：需要折返兩次
            turn1 = extreme(beyond + [pos])
            turn2 = (min if s > 0 else max)(list(stops) + [floor])
            dist = abs(turn1 - pos) + abs(turn1 - turn2) + abs(floor - turn2)
            n_stops = len(stops)
        return base + dist / cfg.speed + n_stops * stop_cost
