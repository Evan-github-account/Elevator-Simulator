"""Elevator group control simulator.

Layout:
  models.py      direction / passenger / hall call
  elevator.py    single-elevator state machine (LOOK) + arrival-time estimate
  building.py    building simulation core (dispatch, boarding, statistics)
  traffic.py     passenger generator
  schedulers/    pluggable group-control algorithms (Strategy pattern)
  benchmark.py   batch comparison of the algorithms
  gui.py         tkinter GUI
"""
from .building import Building, SimConfig
from .elevator import Elevator, ElevatorConfig, ElevatorState
from .models import Direction, HallCall, Passenger
from .schedulers import SCHEDULERS, Scheduler, create_scheduler
from .traffic import TrafficGenerator, TrafficPattern

__all__ = [
    "Building", "SimConfig", "Elevator", "ElevatorConfig", "ElevatorState",
    "Direction", "HallCall", "Passenger", "SCHEDULERS", "Scheduler", "create_scheduler",
    "TrafficGenerator", "TrafficPattern",
]
