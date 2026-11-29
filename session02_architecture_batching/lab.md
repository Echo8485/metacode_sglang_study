# Session 2 실습 — 서버 아키텍처와 부하 곡선

> **55분 라이브 경로:** 필수 2·3·4·6 (45분) + 이동·질문 10분. 실습 1(py-spy)은 선택, 실습 5(open-loop)는 과제의 소규모 필수 확인으로 이동했습니다.
>
> 결과물: `results/s02_*.jsonl|csv|json`, `logs/server_baseline.log`, **`logs/server_s02_base.log`**. 시간과 GPU 예산 $0.8은 RTX 4090 목표이며 아직 학생 하드웨어에서 검증하지 않았습니다.

| # | 실습 | 시간 |
|---|---|---|
| 0 | Pod 준비 + 서버 시작 | 실습 직전 |
| 1 | 프로세스 구조와 스케줄러 스택 | 선택 8분 |
| 2 | 요청 하나를 로그로 추적 | 7분 |
| 3 | Continuous batching 타임라인 | 10분 |
| 4 | 동시성 sweep (closed-loop) ⭐ | 20분 |
| 5 | 도착률 sweep (open-loop) | **과제** |
| 6 | 정리 & Terminate | 8분 |

## 0. 준비

```bash
cd /workspace && git clone --branch main https://github.com/mlleo/metacode_sglang_study.git && cd metacode_sglang_study
bash common/setup_pod.sh
bash common/launch.sh baseline
```

터미널 두 개를 쓰세요 (`tmux`). 터미널 2에서는 실습 2·3의 로그를 띄워 둡니다.

```bash
tail -f logs/server_baseline.log | grep --line-buffered -E "Prefill batch|Decode batch"
```

---

## 1. 프로세스 구조와 스케줄러 스택 — 선택

```bash
ps -eo pid,ppid,comm,args | grep -E "sglang" | grep -v grep
SCHED_PID=$(pgrep -s "$(cat logs/server.pid)" -f 'sglang::scheduler' | head -1)
py-spy dump --pid "$SCHED_PID" | head -40
```

- `nvidia-smi`의 GPU 프로세스 PID와 비교합니다.
- 유휴 상태와 `python3 common/loadgen.py --num 32 --concurrency 16 --output-len 256` 실행 중의 스택을 비교합니다.
- `Permission denied`면 ptrace 권한이 없는 것이므로 [code_map.md](../docs/code_map.md)로 대신합니다.

---

## 2. 요청 하나를 로그로 추적 (7분)

```bash
python3 common/client.py --flush
python3 common/client.py --input-len 2000 --max-new-tokens 200
```

| 확인 | 기대값 | 실제 |
|---|---|---|
| `Prefill batch`의 `#new-seq` | 1 | |
| `#new-token` | 2000 또는 근처 | |
| `#cached-token` | 0 (방금 flush) | |
| 다음 `Decode batch` 줄 수 | 200 step ÷ log interval 40 ≈ 5줄 | |
| `Decode batch`의 `#running-req` | 1 | |
| `gen throughput (token/s)` | ≈ 1000 / ITL(ms) | |

`client.py`의 `itl_ms_median`과 서버 `gen throughput`의 집계 구간이 다를 수 있으므로 정확히 같은 숫자를 요구하지 않습니다.

---

## 3. Continuous batching 타임라인 (10분)

```bash
python3 session02_architecture_batching/code/staggered.py \
  --out results/s02_staggered.json --plot figures/s02_timeline.png
```

1. B, C, E(출력 64)는 A(출력 512)보다 먼저 끝났나요? static batching과 비교하세요.
2. 각 요청의 `first_token_s`가 A의 `finish_s` 전인지 확인합니다.
3. 로그에서 `#running-req`가 늘었다 줄어드는 흐름을 찾습니다.
4. A의 ITL이 단독 실행과 달라졌다면 batch 증가와 다른 요청 prefill이라는 두 설명을 적습니다. 이 실습만으로 둘의 기여를 분리하지 않습니다.

---

## 4. 동시성 sweep — closed-loop ⭐ (20분)

### 4-1. 전용 서버 로그에서 sweep

실습 2·3과 sweep을 한 로그에 섞지 않습니다. 서버를 재시작해 **base sweep 전용 로그**를 만든 뒤 같은 입력·출력·seed로 측정합니다.

```bash
bash common/stop.sh
bash common/launch.sh s02_base
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "1 8 32 64 128" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 common/logparse.py logs/server_s02_base.log \
  > results/s02_base_log_summary.txt
```

스크립트는 각 점에서 cache를 비우고 `--seed 7`을 고정합니다. 요청 수는 `max(32, 4 × 동시성)`이며 완료 수를 검사합니다. **seed를 동시성 값으로 바꾸면 latency뿐 아니라 workload도 함께 바뀝니다.**

| 동시성 | output tok/s | median TTFT | p95 TTFT | p99 TTFT | median ITL | p95 ITL |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | | | | | | |
| 8 | | | | | | |
| 32 | | | | | | |
| 64 | | | | | | |
| 128 | | | | | | |

### 4-2. 해석

1. 동시성 1 → 32에서 throughput과 median ITL은 각각 몇 배인가요?
2. throughput 증가가 둔해지는 지점에서 p95 TTFT, p95 ITL, `#queue-req`를 함께 읽습니다.
3. `token usage`는 **non-evictable/live token 비율**입니다. `available + evictable` token은 제외하므로 radix tree 전체 점유율이 아닙니다. 값이 낮아도 “캐시가 비어 있다”거나 “새 요청이 절대 기다리지 않는다”고 해석할 수 없습니다.
4. 최고 동시성 128도 SLO를 지나면 capacity를 찾은 것이 아닙니다. 과제에서 더 높은 점이 실패할 때까지 늘리고, 마지막 통과점과 첫 실패점을 반복합니다.
5. 이 결과는 **highest measured compliant closed-loop grid point** 후보입니다. open-loop 도착률 capacity와 구분합니다.

---

## 5. 도착률 sweep — 과제에서 필수 확인

라이브 55분을 늘리지 않기 위해 여기서는 원리만 복습합니다. 과제에서는 closed-loop에서 얻은 request throughput을 기준으로 50%와 100% 도착률 두 점을 짧게 실행하고, 완료율·SLO·전용 서버 로그를 제출합니다. 두 점을 open-loop 최대 capacity라고 부르지 않습니다.

---

## 6. 정리 & Terminate (8분)

```bash
bash common/stop.sh
tar czf s02_$(date +%m%d).tgz results logs figures
```

다운로드 → **Terminate** → 실제 사용 시간·비용 기록.

로컬 그래프:

```bash
python3 common/plot.py results/s02_base.csv --x max_concurrency \
  --y output_throughput,p95_ttft_ms,median_itl_ms --logx \
  --out figures/s02_concurrency.png
python3 common/plot.py results/s02_base.csv --x output_throughput \
  --y p95_ttft_ms --annotate max_concurrency --out figures/s02_curve.png
```

## 트러블슈팅

| 증상 | 해결 |
|---|---|
| tokenizer를 못 찾음 | `--model Qwen/Qwen3-1.7B` 또는 `--tokenizer` 인자 확인 |
| sweep이 너무 오래 걸림 | 라이브에서는 강사가 안내한 grid를 사용하고, 확장·반복은 과제에서 수행 |
| 동시성 1의 TTFT가 비정상적으로 큼 | 첫 JIT/워밍업 확인 → `--warmup-requests`를 늘려 재측정 |
| base 로그에 이전 실습이 섞임 | sweep을 다시 실행할 수 있게 `stop` → `launch s02_base`부터 반복. 전체 파일 max를 두 실험의 근거로 쓰지 않음 |
