"""onebatch CSV에서 ON/OFF 행을 workload·repeat 기준으로 짝지어 효과 배율을 만든다.

    python3 session05_execution/code/compare_arms.py results/s05_onebatch.csv \
      --on base,base_2k --off nograph,nograph_2k \
      --keys input_len,output_len,batch_size --metric median_decode_latency_ms \
      --out results/s05_graph_effect.csv

`effect_off_over_on = OFF / ON`이므로 decode latency에서는 1보다 크면 ON이 빠릅니다.
같은 키에 반복 행이 있으면 `--repeat repeat`처럼 짝의 ID 열을 지정하세요. 반복을
평균내지 않고 각 쌍을 보존하므로 Session 6의 짝별 차이 분석에도 사용할 수 있습니다.
"""

from __future__ import annotations

import argparse
import csv
import os


def _index(rows, run_names, keys, metric):
    indexed = {}
    for row in rows:
        if row.get("run_name") not in run_names:
            continue
        key = tuple(row.get(k, "") for k in keys)
        if key in indexed:
            raise ValueError(
                f"같은 arm·키에 행이 여러 개입니다: run={row['run_name']}, key={key}. "
                "반복 ID 열을 --repeat로 지정하세요."
            )
        if row.get(metric) in (None, ""):
            raise ValueError(f"{metric} 값이 없습니다: {row}")
        indexed[key] = row
    return indexed


def join_effects(rows, on_runs, off_runs, keys, metric):
    on = _index(rows, set(on_runs), keys, metric)
    off = _index(rows, set(off_runs), keys, metric)
    if set(on) != set(off):
        raise ValueError(
            f"ON/OFF workload·repeat 짝이 맞지 않습니다. ON만={sorted(set(on) - set(off))}, "
            f"OFF만={sorted(set(off) - set(on))}"
        )
    effects = []
    for row in rows:
        if row.get("run_name") not in on_runs:
            continue
        key = tuple(row.get(k, "") for k in keys)
        if any(effect["key"] == key for effect in effects):
            continue
        on_value = float(on[key][metric])
        off_value = float(off[key][metric])
        if on_value == 0:
            raise ValueError(f"ON 지표가 0이라 배율을 계산할 수 없습니다: key={key}")
        effects.append({
            "key": key,
            "on_run": on[key]["run_name"],
            "off_run": off[key]["run_name"],
            "on_value": on_value,
            "off_value": off_value,
            "effect": off_value / on_value,
        })
    return effects


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--on", required=True, help="ON run_name 목록(쉼표 구분)")
    parser.add_argument("--off", required=True, help="OFF run_name 목록(쉼표 구분)")
    parser.add_argument("--keys", default="input_len,output_len,batch_size", help="짝지을 workload 열")
    parser.add_argument("--repeat", default=None, help="양 arm에 공통으로 있는 반복 ID 열")
    parser.add_argument("--metric", default="median_decode_latency_ms")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    keys = args.keys.split(",")
    if args.repeat and args.repeat not in keys:
        keys.append(args.repeat)
    with open(args.csv, newline="") as stream:
        rows = list(csv.DictReader(stream))
    effects = join_effects(rows, args.on.split(","), args.off.split(","), keys, args.metric)
    fields = keys + ["on_run", "off_run", f"on_{args.metric}", f"off_{args.metric}",
                     "effect_off_over_on"]
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for effect in effects:
            row = dict(zip(keys, effect["key"]))
            row.update({
                "on_run": effect["on_run"],
                "off_run": effect["off_run"],
                f"on_{args.metric}": effect["on_value"],
                f"off_{args.metric}": effect["off_value"],
                "effect_off_over_on": f"{effect['effect']:.4f}",
            })
            writer.writerow(row)
    print(f"saved {len(effects)} paired rows → {args.out}")


if __name__ == "__main__":
    main()
