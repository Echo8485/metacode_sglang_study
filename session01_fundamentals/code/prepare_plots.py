"""Session 1 원시 CSV를 common/plot.py가 읽는 두 개의 tidy CSV로 바꾼다.

batch 그래프는 측정 범위가 다른 HF 수동 decode가 아니라 HF generate()와
SGLang 요청 전체 makespan을 사용한다. input 그래프도 두 측정 범위를 scope에 남긴다.
"""

from __future__ import annotations

import argparse
import csv
import os


def read_csv(path: str) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows → {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manual", required=True)
    parser.add_argument("--hf-generate", required=True)
    parser.add_argument("--sglang", required=True)
    parser.add_argument("--ttft", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    hf_rows = read_csv(args.hf_generate)
    sglang_rows = read_csv(args.sglang)
    def workload(rows: list[dict]) -> list[tuple[str, str, str]]:
        return sorted((r["batch"], r["in_len"], r["out_len"]) for r in rows)

    if workload(hf_rows) != workload(sglang_rows):
        raise SystemExit("두 엔진 CSV의 batch/in_len/out_len 조합이 같아야 공정한 비교가 됩니다.")

    batch_rows = []
    for rows, scope in (
        (hf_rows, "HF generate() batch makespan"),
        (sglang_rows, "SGLang HTTP batch makespan"),
    ):
        for row in rows:
            batch_rows.append({
                "batch": row["batch"],
                "tokens_per_s": row["output_tok_per_s"],
                "batch_makespan_s": row["batch_makespan_s"],
                "scope": scope,
            })

    input_rows = []
    for row in read_csv(args.manual):
        if row["experiment"] == "inlen":
            input_rows.append({
                "input_len": row["in_len"], "ms": row["prefill_ms"],
                "scope": "HF prefill forward only",
            })
    for row in read_csv(args.ttft):
        input_rows.append({
            "input_len": row["input_len"], "ms": row["ttft_ms_p50"],
            "scope": "SGLang client TTFT (HTTP included)",
        })

    os.makedirs(args.out_dir, exist_ok=True)
    write_csv(os.path.join(args.out_dir, "s01_plot_batch.csv"), batch_rows)
    write_csv(os.path.join(args.out_dir, "s01_plot_input.csv"), input_rows)


if __name__ == "__main__":
    main()
