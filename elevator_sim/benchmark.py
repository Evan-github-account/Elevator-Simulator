"""無介面批次比較：同一組亂數種子、同一批乘客，跑每個演算法並比較指標。"""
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
    ("algorithm", "演算法", "{}"),
    ("completed", "完成人數", "{:d}"),
    ("avg_wait", "平均等待(s)", "{:.1f}"),
    ("max_wait", "最長等待(s)", "{:.1f}"),
    ("long_wait_pct", "等待>60s(%)", "{:.1f}"),
    ("avg_ride", "平均乘坐(s)", "{:.1f}"),
    ("avg_journey", "平均總時程(s)", "{:.1f}"),
    ("distance", "總行駛(層)", "{:.0f}"),
    ("stops", "停靠次數", "{:d}"),
]


def format_row(st: Dict) -> List[str]:
    return [fmt.format(st[key]) for key, _, fmt in COLUMNS]
