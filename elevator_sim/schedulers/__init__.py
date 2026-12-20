"""Algorithm registry. Add one line to SCHEDULERS for a new algorithm; it then appears in the GUI."""
from typing import Dict, Type

from .base import Scheduler
from .eta import ETAScheduler
from .nearest_car import NearestCarScheduler
from .round_robin import RoundRobinScheduler
from .zoning import ZoningScheduler

SCHEDULERS: Dict[str, Type[Scheduler]] = {
    cls.key: cls
    for cls in (ETAScheduler, NearestCarScheduler, ZoningScheduler, RoundRobinScheduler)
}


def create_scheduler(key: str) -> Scheduler:
    return SCHEDULERS[key]()


def key_from_label(label: str) -> str:
    for key, cls in SCHEDULERS.items():
        if cls.label == label:
            return key
    raise KeyError(label)


__all__ = ["Scheduler", "SCHEDULERS", "create_scheduler", "key_from_label"]
