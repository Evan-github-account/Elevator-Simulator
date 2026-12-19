"""多電梯排程模擬器。

架構：
  models.py      方向 / 乘客 / 樓層呼叫
  elevator.py    單台電梯狀態機（LOOK 運行）+ 到達時間估算
  building.py    大樓模擬核心（派送、上下車、統計）
  traffic.py     乘客流量產生器
  schedulers/    可插拔的群控排程演算法（Strategy Pattern）
  benchmark.py   演算法批次比較
  gui.py         tkinter 圖形介面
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
