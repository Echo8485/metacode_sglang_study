# 2. 동시성과 SLO

> **하드웨어·증거 경계:** 수치는 H100 SXM 80GB 1장, SGLang 0.5.23, Qwen3-1.7B BF16의 기능 검증 실행입니다. RTX 4090의 latency, 통과 동시성, 수업 시간과 $1.2 과제 예산을 검증한 값이 아닙니다.
>
> 아래에는 초기 H100 아카이브와 **수정된 프로토콜로 다시 완주한 H100 증거**를 구분해 뒀습니다. 최신 재검증은 고정 seed 7, 전용 로그, 더 높은 첫 실패점, 경계 3회 반복, open-loop 두 점을 모두 포함합니다. 학생은 자신의 RTX 4090에서 같은 절차를 반복해야 합니다.

## 질문과 예측

핵심 질문은 “제각각 도착한 요청이 어떻게 한 batch가 되고, SLO를 지키는 최고 **측정** 부하는 어디인가”입니다. 측정 전 예측은 결과와 분리해 적습니다.

| 예측 예시 | 확인할 근거 |
|---|---|
| B·C는 A보다 먼저 끝나고 A가 끝나기 전 첫 token을 받을 것이다 | `arrive_s`, `first_token_s`, `finish_s`, `#running-req` |
| 동시성 1→32에서는 throughput이 크게 늘고 ITL은 조금만 늘 것이다 | closed-loop CSV |
| 입력 2K에서는 TTFT가 먼저 SLO를 위반할 것이다 | A1·A2의 p95 TTFT·ITL과 전용 서버 로그 |
| 최고 grid가 통과하면 capacity를 찾았다고 볼 수 없다 | 더 높은 첫 실패점과 경계 반복 |

## Workload 분석

| 실험 | workload | 측정 경계 |
|---|---|---|
| 단일 요청 | 입력 2,000, 출력 200, flush 후 1개 | 클라이언트 TTFT·ITL + 전용 구간의 Prefill/Decode 로그 |
| 시간차 요청 | 모두 입력 256. A 0.0s/512출력, B 0.3s/64, C 0.6s/64, D 0.9s/256, E 1.2s/64 | 요청별 도착·첫 token·완료 시각 |
| A1 closed-loop | 입력 512, 출력 256, C=1·8·32·64·128, 요청 수 max(32,4C) | 동시성 상한 내 완료 요청의 latency·throughput |
| A2 closed-loop | A1과 같고 입력만 2,048 | A1과 같은 grid·SLO |
| open-loop | 입력 512, 출력 256, Poisson 도착률 | 서버 상태와 무관한 도착률, 완료율과 동시 요청 |

수정된 sweep은 **모든 동시성에서 seed 7**, 매 점 cache flush, `--random-range-ratio 1.0`을 사용합니다. seed를 C로 바꾸면 데이터도 함께 바뀌어 부하만 바꾼 비교가 아닙니다. SLO는 p95 TTFT ≤ 500 ms와 p95 ITL ≤ 50 ms입니다.

## 수정된 프로토콜의 정확한 재현 명령

아래는 새로 실행할 때의 명령입니다. 이 명령으로 기존 H100 수치가 다시 나온다고 주장하지 않습니다.

```bash
# 1) 단일 요청과 continuous batching. 이 로그는 sweep에 재사용하지 않는다.
MODEL=/group-volume/Qwen3-1.7B bash common/launch.sh baseline
python3 common/client.py --flush
python3 common/client.py --input-len 2000 --max-new-tokens 200
python3 session02_architecture_batching/code/staggered.py \
  --out results/s02_staggered.json --plot figures/s02_timeline.png

# 2) A1은 반드시 새 전용 서버 로그에서 실행한다.
bash common/stop.sh
MODEL=/group-volume/Qwen3-1.7B bash common/launch.sh s02_base
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "1 8 32 64 128" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 common/logparse.py logs/server_s02_base.log \
  > results/s02_base_log_summary.txt
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_base.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50

# 3) 최고 grid도 통과하면 같은 서버·로그에서 더 높은 점을 실행한다.
# base 128 통과 시 첫 확장 명령. 256도 통과하면 다음 점으로 반복.
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "256" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base

# 4) A1 확장·반복이 끝난 뒤 A2도 전용 로그로 같은 절차를 수행한다.
bash common/stop.sh
MODEL=/group-volume/Qwen3-1.7B bash common/launch.sh in2k
bash session02_architecture_batching/code/sweep_concurrency.sh \
  in2k "1 8 32 64 128" 2048 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_in2k.jsonl --tag in2k
python3 common/logparse.py logs/server_in2k.log \
  > results/s02_in2k_log_summary.txt
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_in2k.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

각 arm에서 마지막 통과점 `LAST`와 더 높은 첫 실패점 `FIRST`를 찾은 뒤 두 점을 2회 더 실행합니다. 반복 태그·로그를 분리하는 정확한 명령은 [과제의 반복 절](../../session02_architecture_batching/assignment.md#반복-마지막-통과점과-첫-실패점--필수)에 있습니다.

Open-loop 확인은 A1의 마지막 통과점 request throughput의 50%·100%, 각 64개로 실행합니다. 다음 명령은 자기 CSV에서 두 도착률을 계산합니다.

```bash
RATES=$(python3 - <<'PY'
import csv
rows = list(csv.DictReader(open("results/s02_base.csv")))
ok = [r for r in rows if float(r["p95_ttft_ms"]) <= 500 and float(r["p95_itl_ms"]) <= 50]
best = max(ok, key=lambda r: float(r["max_concurrency"]))
rate = float(best["request_throughput"])
print(f"{0.5 * rate:.6g} {rate:.6g}")
PY
)
bash common/stop.sh
MODEL=/group-volume/Qwen3-1.7B bash common/launch.sh s02_open
bash session02_architecture_batching/code/sweep_rate.sh \
  open "$RATES" 512 256 64
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_open.jsonl --tag open
bash common/stop.sh
```

두 짧은 점은 open-loop 최대 capacity가 아니라 교차 확인입니다.

## 원시 근거

다음 `_review` 파일들은 **같은 H100 반복 실행**에서 가져온 원시 JSONL과 그 변환 CSV입니다. 기존 다른 반복의 CSV와 섞지 않도록 이름을 분리했습니다.

| 실험 | 원시 benchmark JSONL | 변환 CSV |
|---|---|---|
| A1 512 | [s02_base_review.jsonl](data/s02_base_review.jsonl) | [s02_base_review.csv](data/s02_base_review.csv) |
| A2 2048 | [s02_in2k_review.jsonl](data/s02_in2k_review.jsonl) | [s02_in2k_review.csv](data/s02_in2k_review.csv) |
| 탐색용 open-loop | [s02_rate_review.jsonl](data/s02_rate_review.jsonl) | [s02_rate_review.csv](data/s02_rate_review.csv) |

아키텍처 근거는 [단일 요청 로그](data/s02_single_request_log.txt), [요청 타이밍 JSON](data/s02_staggered.json), [유휴 스택](data/s02_scheduler_stack.txt)입니다.

이 H100 아카이브의 base 서버 로그에는 앞선 활동이 섞여 있습니다. 따라서 기존 `s02_scheduler.csv`의 whole-file max를 A1·A2 메커니즘 비교의 유효한 matched evidence로 사용하지 않습니다. 새 과제에서는 `server_s02_base.log`, `server_in2k.log`, 반복 로그와 `server_s02_open.log` 원본이 모두 필요합니다.

## 수정된 프로토콜 H100 재검증

### 경계 3회 판정

| 입력 512 실행 | C=128 TTFT / ITL p95 (ms) | C=256 TTFT / ITL p95 (ms) | 판정 |
|---|---|---|---|
| 1 | 393.2 / 6.83 | 766.2 / 11.40 | 128 통과, 256 TTFT 실패 |
| 2 | 403.7 / 6.83 | 760.3 / 11.35 | 동일 |
| 3 | 402.1 / 6.83 | 748.8 / 11.40 | 동일 |

| 입력 2,048 실행 | C=32 TTFT / ITL p95 (ms) | C=64 TTFT / ITL p95 (ms) | 판정 |
|---|---|---|---|
| 1 | 398.0 / 5.38 | 783.4 / 8.34 | 32 통과, 64 TTFT 실패 |
| 2 | 396.9 / 5.38 | 781.8 / 8.34 | 동일 |
| 3 | 458.5 / 5.63 | 777.4 / 8.33 | 동일 |

따라서 이 H100에서는 **highest measured compliant grid point**가 512에서 128, 2K에서 32이고 더 높은 첫 실패점은 각각 256·64입니다. 진짜 capacity 상한이나 4090의 경계로 일반화하지 않습니다. 세 번째 2K C=32는 TTFT 458.5 ms로 기준 500 ms에 더 가까웠으므로 반복 값을 모두 보여야 합니다.

원시 증거:
- A1: [r1 JSONL](data/s02_base_verified.jsonl) · [r1 CSV](data/s02_base_verified.csv) · [r2 JSONL](data/s02_base_r2_verified.jsonl) · [r2 CSV](data/s02_base_r2_verified.csv) · [r3 JSONL](data/s02_base_r3_verified.jsonl) · [r3 CSV](data/s02_base_r3_verified.csv)
- A2: [r1 JSONL](data/s02_in2k_verified.jsonl) · [r1 CSV](data/s02_in2k_verified.csv) · [r2 JSONL](data/s02_in2k_r2_verified.jsonl) · [r2 CSV](data/s02_in2k_r2_verified.csv) · [r3 JSONL](data/s02_in2k_r3_verified.jsonl) · [r3 CSV](data/s02_in2k_r3_verified.csv)
- 전용 로그 요약: [A1](data/s02_base_log_summary_verified.txt) · [A2](data/s02_in2k_log_summary_verified.txt)

### 필수 open-loop 교차 확인

A1 C=128의 request throughput 63.14 req/s에서 50%·100%를 선택해 각 64개를 실행했습니다.

| offered req/s | 완료율 req/s | 완료 수 | 최대 동시 요청 | TTFT / ITL p95 (ms) |
|---:|---:|---:|---:|---|
| 31.57 | 23.40 | 64 | 59 | 21.69 / 6.80 |
| 63.14 | 32.56 | 64 | 64 | 19.94 / 7.94 |

[원시 JSONL](data/s02_open_verified.jsonl) · [CSV](data/s02_open_verified.csv) · [전용 로그 요약](data/s02_open_log_summary_verified.txt)

두 짧은 실행 모두 64개를 완료했지만 offered rate보다 완료율이 낮고 동시 요청이 늘었습니다. 이것은 finite run의 backlog 신호이지 안정 상태의 open-loop 최대 capacity 측정은 아닙니다. 특히 TTFT p95는 낮게 유지됐으므로 완료율만이 아니라 decode·동시 요청·관측 시간을 함께 보고하고, 더 긴 실행으로 지속 backlog인지 확인해야 합니다.

## 초기 H100 아카이브 결과와 계산

### Continuous batching

A는 0.000초에 도착해 1.201초에 끝났고, B는 0.300초에 도착해 0.462초에 끝났습니다. B의 첫 token은 0.314초로 A 완료 전입니다. E는 1.200초에 도착해 1.359초에 끝났습니다. `first_token_s < A.finish_s`와 서버 `#running-req`를 함께 볼 때 iteration 사이에 새 요청이 합류했음을 확인할 수 있습니다.

단일 요청 로그에서는 `#new-seq: 1`, `#new-token: 2000`, `#cached-token: 0`, 다음 decode의 `#running-req: 1`을 확인했습니다. 이것은 HTTP → TokenizerManager → Scheduler prefill → DetokenizerManager 경로의 증거이며, GPU에서 일어난 일을 시간 순으로 분해한 trace는 아닙니다.

### Closed-loop SLO 판정

| 입력 | highest measured compliant closed-loop grid point | output tok/s | p95 TTFT ms | p95 ITL ms | 더 높은 첫 실패점 |
|---:|---:|---:|---:|---:|---|
| 512 | **128** | 16,167.2 | 394.5 | 6.84 | **측정하지 못함** |
| 2,048 | **32** | 4,674.8 | 398.6 | 5.37 | 64: TTFT 793.3 ms, ITL 8.35 ms |

512의 128은 최고 시험점까지 통과했으므로 capacity나 knee가 아닙니다. 256 이상을 재야 합니다. 2,048의 64는 output throughput이 5,660.5 tok/s로 32보다 높아도 TTFT SLO를 위반합니다. “최대 throughput”과 “SLO를 지키는 최고 측정 grid”는 다른 질문입니다. 이 실행은 경계 반복도 없으므로 32·64 판정이 안정적인지는 아직 모릅니다.

완료 조건은 A1·A2 모두 각 점에서 max(32,4C)개입니다. 예를 들어 C=128은 512개를 완료했습니다. 처리량 분모는 전체 benchmark duration이고 개별 요청 E2E 분포와 구분합니다.

Little's law는 `L = λW`입니다. A1 C=128의 측정 평균 동시성 `L=127.255`, request throughput `λ=63.153 req/s`에서 `W=L/λ≈2.015 s`입니다. 여기서 W는 요청별 E2E 합을 사용한 평균입니다. 표의 median E2E를 평균처럼 다른 식에 대입하지 않습니다.

### Open-loop 탐색 실행 — 새 필수 확인을 완료한 것 아님

| 도착률 req/s | 완료율 req/s | 최대 동시 요청 | p95 TTFT ms | p95 ITL ms |
|---:|---:|---:|---:|---:|
| 4 | 4.12 | 13 | 15.93 | 2.72 |
| 24 | 22.73 | 61 | 17.59 | 6.08 |

도착률이 4→24로 늘 때 TTFT만 볼 때는 변화가 작아 보이지만 완료율과 동시 요청은 크게 늘었습니다. 이 여섯 점(4·8·12·16·20·24)은 SLO를 통과했지만 A1 C=128의 request throughput 63.15 req/s 근처를 시험하지 않았습니다. 따라서 새 과제의 50%·100% open-loop 확인이나 최대 open-loop capacity로 사용하지 않습니다.

## 로그 해석과 trade-off

`token usage`는 v0.5.23에서 `(capacity − available − evictable) / capacity`로 계산하는 **non-evictable/live 사용량**입니다. available과 evictable을 제외하므로 전체 radix tree 점유율이 아닙니다. usage가 낮아도 캐시가 비어 있다는 뜻이 아니며, queue가 있으면 긴 prefill, admission 조건, `max_running_requests`를 함께 조사합니다.

- **Prefill 우선의 이득:** 새 요청이 빨리 running batch에 합류하고 batch가 커집니다.
- **Prefill 우선의 비용:** 기존 decode는 그 iteration을 쉬어 ITL이 늘 수 있습니다. 2K에서 p95 TTFT가 먼저 실패했다는 결과만으로 어느 자원이 원인인지 단정하지 않고, matched 로그에서 `#new-token`, `#queue-req`, `#running-req`, live usage를 시간 순으로 읽습니다.
- **Closed-loop의 이점:** grid별 비교가 간단하고 steady-state 처리량을 보기 쉽습니다.
- **Closed-loop의 한계:** 서버가 느려지면 새 도착도 줄어드는 coordinated omission이 있습니다. open-loop으로 교차 확인하되 짧은 두 점으로 안정 상태를 증명하지는 않습니다.

## 흔한 실수

1. 최고 측정점 128이 통과했는데 “capacity=128”이라고 씀 → 더 높은 실패점을 찾고 “최고 측정 통과 grid point”로 제한합니다.
2. 마지막 통과점과 첫 실패점을 한 번만 재거나 반복 평균으로 판정을 숨김 → 두 점을 각각 3회 보고하고 판정이 갈리면 불안정성을 씁니다.
3. C마다 seed를 바꿈 → seed 7과 cache flush를 고정합니다.
4. 이전 실습이 섞인 whole-file 로그 최댓값을 비교함 → `stop` → 전용 tag로 launch하고 원시 서버 로그를 각각 제출합니다.
5. `token usage`를 전체 radix occupancy로 해석함 → non-evictable/live 정의와 available·evictable 제외를 명시합니다.
6. open-loop 두 점이나 높은 output throughput만으로 SLO capacity를 주장함 → 도착률·완료율·두 p95·반복·관측 시간을 함께 봅니다.
7. H100 결과를 RTX 4090 사용자 수나 예산으로 변환함 → 학생 GPU에서 같은 grid를 다시 재고 사용자당 요청 패턴을 별도로 적용합니다.
