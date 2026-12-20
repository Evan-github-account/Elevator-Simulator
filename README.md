# Elevator Group Control Simulator

A multi-elevator group-control scheduling simulator. A building with several elevators serves randomly arriving passengers (or hall calls you press yourself), and you can switch between dispatching algorithms live and compare them on the same traffic.

![Simulator: 12 floors and 4 elevators with hall-call buttons, the algorithm and traffic settings (30 calls/min), live statistics and the dispatch log](docs/images/screenshot.png)

## Run

Double-click **`run.bat`**. On the first run it creates a `.venv` and checks tkinter, then starts the GUI.
Only the Python 3.8+ standard library is used (tick *tcl/tk and IDLE* when installing Python).

```
python main.py                      GUI
python main.py --benchmark          compare all algorithms in the terminal, no GUI
python main.py --benchmark --floors 20 --elevators 6 --pattern UP_PEAK --rate 30 --duration 1800
```

| Option | Default | Description |
|---|---|---|
| `--floors` / `--elevators` | 12 / 4 | building size |
| `--pattern` | `UNIFORM` | traffic pattern: `UNIFORM`, `UP_PEAK` (lobby → upper floors), `DOWN_PEAK` (upper floors → lobby), `LUNCH` (both ways) |
| `--rate` | 12 | passengers per minute |
| `--duration` | 1800 | simulated seconds |

## Using the GUI

**Left: the building.** One row per floor with its ▲ / ▼ call buttons, then one shaft per elevator (E1, E2, ...).

- A lit call button takes the colour of the elevator it is assigned to; the system knows only which buttons are pressed, not how many people wait.
- In each shaft, a dot on the right marks a floor pressed inside that car, and a triangle on the left a hall call assigned to it. With *Zoning*, the elevator's zone is shaded.
- The car shows its direction and floor (▲ / ▼ / ■ idle); it lights up while the doors are open.
- Click ▲ / ▼ on the left to call an elevator (in automatic mode this adds a passenger); click a floor inside a shaft to press that floor in that car.

**Right: the controls.**

- **Dispatching algorithm**: switch at any time; the description of the selected algorithm is shown under the list.
- **Building**: number of floors (2-40) and elevators (1-8), applied with **↻ Apply and reset**.
- **Operating mode**:
  - *Automatic*: passengers arrive by the traffic pattern and rate under **Automatic passengers** (*Pattern*: Uniform, Up peak, Down peak, Lunch; *Call rate* per minute); once inside they press a random floor in their direction.
  - *Fully manual*: no automatic passengers. Click ▲ / ▼ on the left for hall calls; choose an **Elevator** under **Car buttons** and press its floor buttons (or click a floor in its shaft).
- **Simulation speed** slider; **⏸ Pause / ▶ Resume**.
- **Live statistics**: simulated time, passengers generated / delivered, lit calls, stops, hourly throughput, average / maximum wait, share waiting more than 60 s, average ride and total journey time, floors travelled.
- **Dispatch log / Elevator status** tabs at the bottom right: the latest assignments and button presses, and per elevator its floor, direction, state (idle / moving / doors open) and stops.
- **📊 Compare**: opens the *Algorithm comparison* window. Set the **Simulated time (s)** and press **Run comparison**: every algorithm runs on the same random seed and the same passengers (the current building, pattern and call rate), and the results are listed best first; the green row has the shortest average wait.

## Algorithms

| Algorithm | Idea |
|---|---|
| **Shortest ETA** (`eta`) | Simulates each elevator's arrival time at the calling floor along its LOOK route (including intermediate stops) and picks the smallest; re-evaluates every second and reassigns the call if another elevator is clearly faster. |
| **Nearest car** (`nearest`) | Classic figure of suitability: an elevator moving towards the call in the same direction scores highest, one approaching in the opposite direction next, and one moving away lowest. |
| **Zoning** (`zoning`) | Floors from 2F up are split into equal zones, one per elevator; the lobby (1F) is shared. Within a zone, ETA picks the car. |
| **Round robin** (`round_robin`) | Hands calls to each elevator in turn; a baseline for comparison. |

Every elevator runs the LOOK algorithm (keep going in the current direction while there are calls ahead, then reverse). The elevator only decides *how* to run; *which* elevator takes a call is the scheduler's job, so the two are independent.

### Example comparison

`python main.py --benchmark --duration 900` (12 floors, 4 elevators, uniform traffic, 12 passengers/min, seed 2026):

| Algorithm | Delivered | Avg wait (s) | Max wait (s) | Avg ride (s) | Avg journey (s) | Floors travelled | Stops |
|---|---|---|---|---|---|---|---|
| Shortest ETA | 181 | **1.8** | 17.3 | 6.4 | **8.2** | 1027 | 339 |
| Nearest car | 181 | 2.9 | 21.5 | 6.5 | 9.4 | 968 | 339 |
| Round robin | 181 | 3.3 | 15.7 | 6.2 | 9.5 | 1357 | 345 |
| Zoning | 182 | 6.0 | 45.6 | 6.6 | 12.6 | 1256 | 334 |

With `--pattern UP_PEAK --rate 30` (morning peak, lobby to upper floors), zoning moves up to second place (average wait 2.9 s, behind ETA at 2.5 s) while round robin falls far behind (6.9 s).

## Project layout

```
main.py                    entry point (GUI or --benchmark)
run.bat                    one-click launcher (creates .venv)
elevator_sim/
  models.py                direction / passenger / hall call
  elevator.py              single-elevator state machine (LOOK) + arrival-time estimation
  building.py              building simulation core (dispatch, boarding, statistics)
  traffic.py               passenger generator (Poisson arrivals)
  benchmark.py             batch comparison of the algorithms
  gui.py                   tkinter GUI
  schedulers/              pluggable group-control algorithms (Strategy pattern)
    base.py                Scheduler interface
    eta.py, nearest_car.py, zoning.py, round_robin.py
```

## Adding an algorithm

1. Subclass `Scheduler` (`schedulers/base.py`) and set `key`, `label` and `description`.
2. Implement `select()`: pick one of the candidate elevators to serve a hall call.
3. Optionally override `reset()` for initialisation and `on_tick()` for dynamic reassignment.
4. Register the class in `SCHEDULERS` in `schedulers/__init__.py`; it appears in the GUI and the benchmark automatically.
