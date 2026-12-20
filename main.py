"""Elevator group control simulator - entry point.

  python main.py                 start the GUI
  python main.py --benchmark     compare all algorithms in the terminal
"""
import argparse
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="Elevator group control simulator")
    ap.add_argument("--benchmark", action="store_true", help="compare all algorithms without opening the GUI")
    ap.add_argument("--floors", type=int, default=12)
    ap.add_argument("--elevators", type=int, default=4)
    ap.add_argument("--pattern", default="UNIFORM", help="UNIFORM / UP_PEAK / DOWN_PEAK / LUNCH")
    ap.add_argument("--rate", type=float, default=12.0, help="passengers per minute")
    ap.add_argument("--duration", type=float, default=1800.0, help="simulated seconds")
    args = ap.parse_args()

    if args.benchmark:
        from elevator_sim.benchmark import COLUMNS, format_row, run_benchmark
        from elevator_sim.traffic import TrafficPattern

        res = run_benchmark(args.floors, args.elevators,
                            TrafficPattern.from_label(args.pattern.upper()), args.rate, args.duration)
        headers = [h for _, h, _ in COLUMNS]
        rows = [format_row(r) for r in sorted(res, key=lambda r: r["avg_wait"])]
        widths = [max(len(h), *(len(r[i]) for r in rows)) + 2 for i, h in enumerate(headers)]
        print(" | ".join(h.ljust(w) for h, w in zip(headers, widths)))
        for r in rows:
            print(" | ".join(v.ljust(w) for v, w in zip(r, widths)))
        return 0

    from elevator_sim.gui import run
    run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
