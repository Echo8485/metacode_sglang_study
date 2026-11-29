"""8K/16K interference CSV를 한 표로 묶고 worst-gap SLO로 설정을 고른다.

    python session04_scheduler/code/analyze_interference.py \
        results/s04_homework/s04_interference.csv results/s04_interference.csv \
        --slo-worst-gap-ms 100 --out results/s04_slo.csv --plot figures/s04_slo.png

1차 기준은 피해자별 최대 SSE chunk 간격의 최댓값이다. pooled p99는 함께 저장하고
아래 그림에만 보조 지표로 그린다. 이 값들은 클라이언트 관찰이며 엔진의 token 생성
시각이나 개별 prefill chunk 시간은 아니다.
"""

from __future__ import annotations

import argparse
import csv
import os
from collections import defaultdict


REQUIRED = {
    "tag", "run_id", "aggressor_in", "victim_in", "victim_out", "aggressor_at",
    "victim_itl_ms_p99", "victim_worst_gap_ms_mean", "victim_worst_gap_ms_max",
    "aggressor_ttft_ms_mean",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csvs", nargs="+")
    parser.add_argument("--slo-worst-gap-ms", type=float, default=100.0)
    parser.add_argument("--out", default="results/s04_slo.csv")
    parser.add_argument("--plot", default=None)
    args = parser.parse_args()

    rows = []
    for path in args.csvs:
        with open(path, newline="") as stream:
            reader = csv.DictReader(stream)
            missing = REQUIRED - set(reader.fieldnames or [])
            if missing:
                parser.exit(2, f"{path}: 필수 열 누락: {', '.join(sorted(missing))}\n")
            for row in reader:
                row["source_csv"] = path
                worst = float(row["victim_worst_gap_ms_max"])
                row["slo_worst_gap_ms"] = args.slo_worst_gap_ms
                row["slo_pass"] = "yes" if worst <= args.slo_worst_gap_ms else "no"
                row["selected"] = ""
                rows.append(row)
    if not rows:
        parser.exit(2, "분석할 행이 없습니다.\n")

    groups = defaultdict(list)
    for row in rows:
        groups[int(row["aggressor_in"])].append(row)
    for length, group in sorted(groups.items()):
        passing = [row for row in group if row["slo_pass"] == "yes"]
        if passing:
            best = min(passing, key=lambda row: (float(row["aggressor_ttft_ms_mean"]), row["tag"], row["run_id"]))
            best["selected"] = "yes"
            print(
                f"aggressor_in={length}: {best['tag']} run_id={best['run_id']} 선택 — "
                f"worst-gap max={float(best['victim_worst_gap_ms_max']):.2f} ms, "
                f"p99={float(best['victim_itl_ms_p99']):.2f} ms(보조), "
                f"aggressor TTFT={float(best['aggressor_ttft_ms_mean']):.2f} ms"
            )
        else:
            print(f"aggressor_in={length}: worst-gap SLO를 만족하는 설정이 없습니다.")

    rows.sort(key=lambda row: (int(row["aggressor_in"]), row["tag"], row["run_id"]))
    fieldnames = list(dict.fromkeys(key for row in rows for key in row))
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print("saved", args.out)

    if args.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        lengths = sorted(groups)
        colors = {length: f"C{i}" for i, length in enumerate(lengths)}
        fig, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
        for axis, metric, title in (
            (axes[0], "victim_worst_gap_ms_max", "Primary: max of per-victim worst SSE chunk gaps"),
            (axes[1], "victim_itl_ms_p99", "Secondary: pooled SSE chunk-gap p99"),
        ):
            for row in rows:
                length = int(row["aggressor_in"])
                axis.scatter(
                    float(row["aggressor_ttft_ms_mean"]), float(row[metric]),
                    color=colors[length], marker="o" if row["tag"] == "chunk1024" else "s",
                    s=80 if row["selected"] else 35,
                    edgecolors="black" if row["selected"] else "none",
                    label=f"{length} tokens" if metric == "victim_worst_gap_ms_max" and row is groups[length][0] else None,
                )
            axis.set_ylabel("ms")
            axis.set_title(title, fontsize=10)
            axis.grid(alpha=0.3)
        axes[0].axhline(args.slo_worst_gap_ms, color="red", linestyle="--", label="worst-gap SLO")
        axes[0].legend()
        axes[1].set_xlabel("aggressor TTFT (ms)")
        fig.suptitle("Client observations — not engine token or individual prefill-chunk timings")
        fig.tight_layout()
        os.makedirs(os.path.dirname(args.plot) or ".", exist_ok=True)
        fig.savefig(args.plot, dpi=150)
        plt.close(fig)
        print("saved", args.plot)


if __name__ == "__main__":
    main()
