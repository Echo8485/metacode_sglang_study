"""Speculative decoding(NGRAM)이 '언제' 이득인가: 반복적인 출력 vs 창의적인 출력, 동시성 1 vs 8.

NGRAM은 별도의 draft 모델 없이, 이미 본 token 시퀀스(프롬프트+생성분)에서 "다음에 올 법한 token 열"을 찾아
target 모델이 한 번에 검증한다. 출력이 입력을 많이 베끼는 작업(코드 수정, 문서 교정, 요약에서 인용)에 강하다.

    # 1) 기준선
    bash common/launch.sh spec_off --mem-fraction-static 0.7 --cuda-graph-max-bs-decode 8
    python session05_execution/code/spec_ngram.py --tag off --out results/s05_spec.csv
    bash common/stop.sh
    # 2) NGRAM (SGLang 문서 예시 설정)
    bash common/launch.sh spec_ngram --speculative-algorithm NGRAM --speculative-num-draft-tokens 16 \
        --speculative-ngram-max-bfs-breadth 10 --mem-fraction-static 0.7 --cuda-graph-max-bs-decode 8
    python session05_execution/code/spec_ngram.py --tag ngram --out results/s05_spec.csv
    grep "accept len" logs/server_spec_ngram.log | tail -5
    bash common/stop.sh

두 arm 모두 greedy + ignore_eos + 같은 max_new_tokens로 실행합니다. 요청별 output hash는
기본적으로 results/s05_spec_outputs.jsonl에 raw text와 함께 저장합니다. prompt/작업량 불일치는 거부하고,
출력 text 차이는 divergence 수치로 기록합니다. post-TTFT token 수는
completion_tokens - first_chunk_tokens입니다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "common"))
from client import DEFAULT_URL, generate  # noqa: E402
from metrics import append_csv  # noqa: E402

DOC = (
    "def binary_search(arr, target):\n"
    "    lo, hi = 0, len(arr) - 1\n"
    "    while lo <= hi:\n"
    "        mid = (lo + hi) // 2\n"
    "        if arr[mid] == target:\n"
    "            return mid\n"
    "        elif arr[mid] < target:\n"
    "            lo = mid + 1\n"
    "        else:\n"
    "            hi = mid - 1\n"
    "    return -1\n"
)
WORKLOADS = {
    # 출력이 입력을 거의 그대로 베낀다 → n-gram 추측이 잘 맞는다
    "repetitive": lambda i: (f"Here is a Python file (version {i}):\n\n{DOC * 4}\n"
                             "Rewrite the file exactly, but rename the function to `bsearch`. Output only code:\n\n"),
    # 출력이 입력과 무관하다 → 추측이 거의 안 맞는다
    "creative": lambda i: f"Write an imaginative short story (#{i}) about a dragon who loves astronomy.\n\n",
}


def save_outputs(path, tag: str, workload: str, concurrency: int, results) -> dict:
    """요청별 raw text와 출력 해시를 보존하고 다른 arm과의 divergence를 반환한다."""
    path = os.fspath(path)
    previous = []
    if os.path.exists(path):
        with open(path) as f:
            previous = [json.loads(line) for line in f if line.strip()]
    records = [{
        "tag": tag,
        "workload": workload,
        "concurrency": concurrency,
        "request_index": i,
        "completion_tokens": r["n"],
        "first_chunk_tokens": r["first_chunk_tokens"],
        "prompt_sha256": r["prompt_sha256"],
        "output_sha256": r["output_sha256"],
        "text": r["text"],
    } for i, r in enumerate(results)]
    latest_other = {}
    for old in previous:
        if old["tag"] != tag and old["workload"] == workload and old["concurrency"] == concurrency:
            key = (old["workload"], old["concurrency"], old["request_index"])
            latest_other[key] = old
    has_other_history = any(old["tag"] != tag for old in previous)
    if has_other_history and not latest_other:
        raise ValueError(f"{workload} c={concurrency}의 cross-arm 출력 비교 짝이 없습니다.")
    new_keys = {(r["workload"], r["concurrency"], r["request_index"]) for r in records}
    if latest_other and new_keys != set(latest_other):
        raise ValueError(f"{workload} c={concurrency}의 cross-arm 출력 비교 짝이 불완전합니다.")
    comparisons = len(records) if latest_other else 0
    mismatches = 0
    for new in records:
        key = (new["workload"], new["concurrency"], new["request_index"])
        old = latest_other.get(key)
        if old is None:
            continue
        if new["prompt_sha256"] != old["prompt_sha256"] or new["completion_tokens"] != old["completion_tokens"]:
            raise ValueError(f"arm 사이 입력 또는 작업량이 다릅니다: {old} vs {new}")
        if new["output_sha256"] != old["output_sha256"]:
            mismatches += 1
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a") as f:
        for record in records:
            f.write(json.dumps(record, sort_keys=True) + "\n")
    return {
        "output_mismatch_count": mismatches,
        "output_comparisons": comparisons,
        "output_match_percent": (
            round(100.0 * (comparisons - mismatches) / comparisons, 4) if comparisons else None
        ),
    }


def run(prompt_fn, concurrency: int, n: int, max_new: int, url: str):
    def one(i):
        prompt = prompt_fn(i)
        r = generate(prompt=prompt, max_new_tokens=max_new, ignore_eos=True, url=url)
        n = r["completion_tokens"] or 0
        if n != max_new or not r.get("stream_done"):
            raise ValueError(
                f"요청 {i}는 같은 작업량을 완료하지 않았습니다: "
                f"completion_tokens={n}, expected={max_new}, stream_done={r.get('stream_done')}"
            )
        decode_s = r["e2e"] - (r["ttft"] or 0)
        toks = n - (r["first_chunk_tokens"] or 0)
        return {"tok_per_s": toks / decode_s if decode_s > 0 else 0, "ttft": r["ttft"],
                "itl_p50": statistics.median(r["itls"]) if r["itls"] else 0, "n": n,
                "first_chunk_tokens": r["first_chunk_tokens"],
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                "output_sha256": hashlib.sha256(r["text"].encode("utf-8")).hexdigest(),
                "text": r["text"]}
    with ThreadPoolExecutor(concurrency) as ex:
        return list(ex.map(one, range(n)))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--tag", required=True)
    p.add_argument("--concurrency", default="1,8")
    p.add_argument("--max-new-tokens", type=int, default=400)
    p.add_argument("--out", default="results/s05_spec.csv")
    p.add_argument("--outputs", default=None, help="요청별 출력 해시 JSONL (기본: --out 이름 + _outputs.jsonl)")
    args = p.parse_args()
    output_path = args.outputs or os.path.splitext(args.out)[0] + "_outputs.jsonl"

    run(WORKLOADS["creative"], 1, 1, 16, args.url)  # warm-up
    for name, fn in WORKLOADS.items():
        for c in [int(x) for x in args.concurrency.split(",")]:
            res = run(fn, c, max(c * 2, 4), args.max_new_tokens, args.url)
            divergence = save_outputs(output_path, args.tag, name, c, res)
            row = {
                "tag": args.tag, "workload": name, "concurrency": c, **divergence,
                "per_req_decode_tok_per_s": statistics.median(r["tok_per_s"] for r in res),
                "itl_ms_p50": statistics.median(r["itl_p50"] for r in res) * 1000,
                "ttft_ms_p50": statistics.median(r["ttft"] for r in res) * 1000,
                "completion_len_mean": statistics.mean(r["n"] for r in res),
                "first_chunk_tokens_median": statistics.median(r["first_chunk_tokens"] for r in res),
            }
            print("  ".join(f"{k}={v:.1f}" if isinstance(v, float) else f"{k}={v}" for k, v in row.items()))
            append_csv(args.out, row)


if __name__ == "__main__":
    main()
