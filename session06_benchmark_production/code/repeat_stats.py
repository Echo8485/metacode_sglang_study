"""같은 실험을 N번 반복한 결과(CSV)에서 평균 ± 95% 신뢰구간을 계산한다.

    # 순수 실행 반복성: 같은 설정·같은 workload를 3번 (seed 고정)
    for i in 1 2 3; do python common/loadgen.py --num 64 --concurrency 16 --tag rep --seed 42 --flush --out results/s06_rep.csv; done
    python session06_benchmark_production/code/repeat_stats.py results/s06_rep.csv --group tag \
        --metrics output_tok_per_s,ttft_ms_p50,ttft_ms_p99,itl_ms_p99

    # 두 설정을 같은 seed로 짝지었다면 candidate - baseline의 CI까지 계산
    python session06_benchmark_production/code/repeat_stats.py results/final/runs.csv \
        --group config --baseline baseline --candidate mine --pair-by profile,seed \
        --metrics output_tok_per_s,ttft_ms_p95

설정별 CI의 겹침은 차이의 CI를 대신하지 않습니다. `--baseline/--candidate`를 쓰면
중복·누락된 pair를 오류로 거부하고 각 pair의 차이와 평균 차이의 95% CI를 출력합니다.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
from collections import defaultdict

# 양측 95% t 값 (자유도 = n-1)
T95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
    6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
    12: 2.179, 15: 2.131, 20: 2.086, 30: 2.042, 60: 2.000, 120: 1.980,
}


def _mean_half_width(xs):
    mean = statistics.mean(xs)
    if len(xs) < 2:
        return mean, None
    df = max(value for value in T95 if value <= len(xs) - 1)
    return mean, T95[df] * statistics.stdev(xs) / math.sqrt(len(xs))


def show_paired(rows, group, baseline, candidate, pair_by, metrics):
    pairs = {}
    for row in rows:
        if row.get(group) not in (baseline, candidate):
            continue
        key = tuple(row.get(column, "") for column in pair_by)
        arm_pairs = pairs.setdefault(key, {})
        arm = row[group]
        if arm in arm_pairs:
            raise ValueError(f"같은 arm·pair key에 중복 행이 있습니다: {arm}, {dict(zip(pair_by, key))}")
        arm_pairs[arm] = row
    missing = [key for key, arms in pairs.items() if set(arms) != {baseline, candidate}]
    if missing or not pairs:
        raise ValueError(f"완전한 baseline/candidate 짝이 필요합니다. 불완전한 pair key: {missing}")
    print(f"\npaired {candidate} - {baseline} (pair-by={','.join(pair_by)})")
    for metric in metrics:
        differences = []
        for key in sorted(pairs):
            arms = pairs[key]
            a, b = float(arms[baseline][metric]), float(arms[candidate][metric])
            if not math.isfinite(a) or not math.isfinite(b):
                raise ValueError(f"짝별 지표가 유한한 숫자가 아닙니다: {metric}, {key}")
            differences.append(b - a)
        mean, half = _mean_half_width(differences)
        interval = "n/a" if half is None else f"[{mean-half:+.2f}, {mean+half:+.2f}]"
        print(f"  {metric:<26} n={len(differences)}  "
              f"differences={','.join(f'{x:+.1f}' for x in differences)}  "
              f"mean={mean:+.2f}  95% CI={interval}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--group", default="tag")
    p.add_argument("--metrics", default="output_tok_per_s,ttft_ms_p50,ttft_ms_p99,itl_ms_p50,itl_ms_p99")
    p.add_argument("--baseline", help="짝별 차이에서 뺄 arm의 group 값")
    p.add_argument("--candidate", help="짝별 차이에서 기준이 될 arm의 group 값 (candidate - baseline)")
    p.add_argument("--pair-by", help="같은 workload/반복을 식별하는 열(쉼표 구분). 예: profile,seed")
    args = p.parse_args()
    if bool(args.baseline) != bool(args.candidate):
        p.error("--baseline과 --candidate는 함께 지정해야 합니다.")
    if args.baseline and not args.pair_by:
        p.error("짝별 비교에는 --pair-by가 필요합니다.")
    if args.pair_by and not args.baseline:
        p.error("--pair-by는 --baseline/--candidate와 함께 사용합니다.")

    groups = defaultdict(list)
    with open(args.csv) as f:
        all_rows = list(csv.DictReader(f))
    for row in all_rows:
        groups[row[args.group]].append(row)

    metrics = args.metrics.split(",")
    print(f"{'group':<16}{'n':>3}  " + "  ".join(f"{m:>26}" for m in metrics))
    for g, group_rows in groups.items():
        cells = []
        for m in metrics:
            xs = [float(r[m]) for r in group_rows if r.get(m) not in (None, "")]
            xs = [x for x in xs if math.isfinite(x)]
            if len(xs) < 2:
                cells.append(f"{xs[0] if xs else float('nan'):>26.1f}")
                continue
            # 표에 없는 자유도는 바로 아래 t 값을 써서 구간을 조금 넓게 잡는다.
            mean, half = _mean_half_width(xs)
            assert half is not None  # len(xs) >= 2인 분기
            relative = f" ({half / abs(mean) * 100:4.1f}%)" if mean else ""
            cells.append(f"{mean:>12.1f} ± {half:>7.1f}{relative}")
        print(f"{g:<16}{len(group_rows):>3}  " + "  ".join(cells))
    if args.baseline:
        show_paired(all_rows, args.group, args.baseline, args.candidate, args.pair_by.split(","), metrics)


if __name__ == "__main__":
    main()
