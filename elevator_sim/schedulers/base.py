"""Group-control algorithm interface (Strategy pattern).

To add an algorithm:
  1. subclass Scheduler and set key / label / description
  2. implement select(): pick one of the candidate elevators to serve the hall call
  3. (optional) override reset() for initialisation and on_tick() for dynamic reassignment
  4. register it in SCHEDULERS in schedulers/__init__.py
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List

from ..elevator import Elevator
from ..models import HallCall

if TYPE_CHECKING:
    from ..building import Building


class Scheduler(ABC):
    key: str = "base"
    label: str = "Base"
    description: str = ""

    def reset(self, building: "Building") -> None:
        """Called when the algorithm is created or switched to."""

    @abstractmethod
    def select(self, call: HallCall, candidates: List[Elevator], building: "Building") -> Elevator:
        """Choose the elevator that serves this call."""

    def on_tick(self, building: "Building", dt: float) -> None:
        """Called every simulation sub-step; can be used for dynamic reassignment."""

    # shared helpers -------------------------------------------------------------
    @staticmethod
    def eta_cost(e: Elevator, call: HallCall) -> float:
        return e.estimate_time_to(call.floor, call.direction)
