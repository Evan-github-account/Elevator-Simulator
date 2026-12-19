"""多電梯群控排程模擬器 — 進入點。

  python main.py                 啟動圖形介面
  python main.py --benchmark     終端機批次比較所有演算法
"""
import argparse
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="多電梯群控排程模擬器")
    ap.add_argument("--benchmark", action="store_true", help="不開介面，直接比較所有演算法")
    ap.add_argument("--floors", type=int, default=12)
    ap.add_argument("--elevators", type=int, default=4)
    ap.add_argument("--pattern", default="UNIFORM", help="UNIFORM / UP_PEAK / DOWN_PEAK / LUNCH")
    ap.add_argument("--rate", type=float, default=12.0, help="每分鐘乘客數")
    ap.add_argument("--duration", type=float, default=1800.0, help="模擬秒數")
    args = ap.parse_args()

    if args.benchmark:
        from elevator_sim.benchmark import COLUMNS, format_row, run_benchmark
        from elevator_sim.traffic import TrafficPattern

        res = run_benchmark(args.floors, args.elevators,
                            TrafficPattern.from_label(args.pattern.upper()), args.rate, args.duration)
        headers = [h for _, h, _ in COLUMNS]
        rows = [format_row(r) for r in sorted(res, key=lambda r: r["avg_wait"])]
        widths = [max(len(h) * 2, *(len(r[i]) for r in rows)) + 2 for i, h in enumerate(headers)]
        print(" | ".join(h.ljust(w - len(h)) for h, w in zip(headers, widths)))
        for r in rows:
            print(" | ".join(v.ljust(w) for v, w in zip(r, widths)))
        return 0

    from elevator_sim.gui import run
    run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
