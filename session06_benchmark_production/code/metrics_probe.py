"""Prometheus `/metrics`를 읽어 핵심 지표를 사람이 읽는 형태로 보여 준다.
서버를 `--enable-metrics`로 띄워야 합니다.

    bash common/launch.sh metrics --enable-metrics
    python session06_benchmark_production/code/metrics_probe.py              # 현재 값
    python session06_benchmark_production/code/metrics_probe.py --watch 2    # 2초마다 갱신 (부하를 걸면서 보기)

    # 같은 서버를 재시작하지 않고 부하 전후 snapshot을 저장하면 구간 histogram/counter를 계산
    python session06_benchmark_production/code/metrics_probe.py --snapshot results/metrics_before.json
    # ... 부하 ...
    python session06_benchmark_production/code/metrics_probe.py \
      --before results/metrics_before.json --snapshot results/metrics_after.json

histogram(TTFT, ITL)은 누적 bucket이라 기본 출력은 '서버가 켜진 뒤 전체'의 분포입니다.
`--before` 출력에서 counter/histogram은 post-pre이고 gauge는 post 시점 값입니다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "common"))
from client import DEFAULT_URL  # noqa: E402

_LINE = re.compile(r'^(sglang:[a-z_]+)(\{[^}]*\})?\s+([-+eE0-9.naNinf]+)$')
GAUGES = ["num_running_reqs", "num_queue_reqs", "token_usage", "num_used_tokens", "gen_throughput", "cache_hit_rate"]
COUNTERS = ["prompt_tokens_total", "generation_tokens_total"]
HISTS = ["time_to_first_token_seconds", "inter_token_latency_seconds"]


def scrape(url: str) -> dict:
    text = requests.get(f"{url}/metrics", timeout=5).text
    out: dict = {}
    bucket_acc: dict = {}
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if not m:
            continue
        name, labels, val = m.group(1)[len("sglang:"):], m.group(2) or "", float(m.group(3))
        le = re.search(r'le="([^"]+)"', labels)
        if name.endswith("_bucket") and le:
            boundary = float(le.group(1))
            by_le = bucket_acc.setdefault(name, {})
            by_le[boundary] = by_le.get(boundary, 0.0) + val
        else:
            out[name] = out.get(name, 0.0) + val if name.endswith("_total") or name.endswith("_count") or name.endswith("_sum") else val
    # is_streaming/model_name 등 label이 다른 series도 count/sum과 같은 방식으로 합산한다.
    for name, by_le in bucket_acc.items():
        out[name] = sorted(by_le.items())
    return out


def subtract_metrics(before: dict, after: dict) -> dict:
    """같은 서버의 두 scrape에서 누적 counter/histogram만 구간 차이로 바꾼다."""
    delta = {}
    for name, value in after.items():
        old = before.get(name, [] if isinstance(value, list) else 0.0)
        if isinstance(value, list):
            old_by_le = dict(old)
            bucket_delta = [(le, count - old_by_le.get(le, 0.0)) for le, count in value]
            if any(count < 0 for _, count in bucket_delta):
                raise ValueError(f"counter가 감소했습니다({name}). 서버 재시작 없는 같은 서버의 snapshot인지 확인하세요.")
            delta[name] = bucket_delta
        elif name.endswith("_total") or name.endswith("_count") or name.endswith("_sum"):
            value_delta = value - old
            if value_delta < 0:
                raise ValueError(f"counter가 감소했습니다({name}). 서버 재시작 없는 같은 서버의 snapshot인지 확인하세요.")
            delta[name] = value_delta
        else:
            delta[name] = value  # gauge는 차이가 아니라 post 시점 값
    return delta


def hist_quantile(buckets, q):
    """Prometheus histogram_quantile과 같은 방식의 근사 (bucket 경계 선형 보간)."""
    buckets = sorted(buckets)
    total = buckets[-1][1] if buckets else 0
    if total == 0:
        return float("nan")
    rank, prev_le, prev_c = q * total, 0.0, 0.0
    for le, c in buckets:
        if c >= rank:
            if le == float("inf"):
                return prev_le
            return prev_le + (le - prev_le) * ((rank - prev_c) / (c - prev_c) if c > prev_c else 0)
        prev_le, prev_c = le, c
    return prev_le


def show(m: dict) -> None:
    for g in GAUGES:
        if g in m:
            print(f"  {g:<26} {m[g]:,.3f}")
    for c in COUNTERS:
        if c in m:
            print(f"  {c:<26} {m[c]:,.0f}")
    for h in HISTS:
        b = m.get(h + "_bucket")
        if b:
            print(f"  {h:<26} p50≈{hist_quantile(b, .5) * 1000:.1f} ms  p99≈{hist_quantile(b, .99) * 1000:.1f} ms  "
                  f"(n={int(m.get(h + '_count', 0))})")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--watch", type=float, default=0)
    p.add_argument("--snapshot", help="현재 scrape을 JSON으로 저장할 경로")
    p.add_argument("--before", help="이전 snapshot JSON. 현재 scrape과 빼서 구간 지표를 출력")
    args = p.parse_args()
    if args.watch and (args.snapshot or args.before):
        p.error("--watch와 --snapshot/--before는 함께 쓰지 않습니다.")
    while True:
        m = scrape(args.url)
        if not m:
            print("sglang: 지표가 없습니다. 서버를 --enable-metrics로 띄웠나요?")
            return
        if args.snapshot:
            os.makedirs(os.path.dirname(args.snapshot) or ".", exist_ok=True)
            with open(args.snapshot, "w") as f:
                json.dump({"unix_time": time.time(), "metrics": m}, f, indent=2)
        print(time.strftime("%H:%M:%S"))
        if args.before:
            with open(args.before) as f:
                before = json.load(f)["metrics"]
            print("부하 구간 (post-pre; gauge는 post 시점)")
            show(subtract_metrics(before, m))
        else:
            show(m)
        if not args.watch:
            break
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
