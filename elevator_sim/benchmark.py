"""Batch comparison without the GUI: every algorithm runs on the same random seed and passengers."""
from __future__ import annotations

from typing import Callable, Dict, List, Optional

from .building import Building, SimConfig
from .elevator import ElevatorConfig
from .schedulers import SCHEDULERS
from .traffic import TrafficGenerator, TrafficPattern


def run_benchmark(num_floors: int = 12, num_elevators: int = 4,
                  pattern: TrafficPattern = TrafficPattern.UNIFORM, rate_per_min: float = 12.0,
                  duration: float = 1800.0, seed: int = 2026, dt: float = 0.1,
                  progress: Optional[Callable[[str], None]] = None) -> List[Dict]:
    results = []
    for cls in SCHEDULERS.values():
        if progress:
            progress(cls.label)
        cfg = SimConfig(num_floors, num_elevators, ElevatorConfig())
        b = Building(cfg, cls(), TrafficGenerator(pattern, rate_per_min, seed))
        while b.time < duration:
            b.step(dt)
        st = b.stats()
        st["algorithm"] = cls.label
        results.append(st)
    return results


COLUMNS = [
    ("algorithm", "Algorithm", "{}"),
    ("completed", "Delivered", "{:d}"),
    ("avg_wait", "Avg wait (s)", "{:.1f}"),
    ("max_wait", "Max wait (s)", "{:.1f}"),
    ("long_wait_pct", "Wait > 60 s (%)", "{:.1f}"),
    ("avg_ride", "Avg ride (s)", "{:.1f}"),
    ("avg_journey", "Avg journey (s)", "{:.1f}"),
    ("distance", "Floors travelled", "{:.0f}"),
    ("stops", "Stops", "{:d}"),
]


def format_row(st: Dict) -> List[str]:
    return [fmt.format(st[key]) for key, _, fmt in COLUMNS]
