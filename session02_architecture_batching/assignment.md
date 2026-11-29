# Session 2 과제 — “이 서버는 어디까지 받을 수 있는가?”

> 마감: Session 3 시작 24시간 전 PR · GPU 예산 **$1.2 목표** (RTX 4090 시간·비용은 아직 검증되지 않았으므로 실제 사용량 기록)
>
> 제출: `submissions/session02/<github-id>/`

## 시나리오

사내 코딩 어시스턴트를 RTX 4090 한 장 + Qwen3-1.7B로 운영하려고 합니다.

> “응답 시작 p95가 0.5초 안에, token 간격 p95가 50 ms 이하이려면 동시에 몇 명까지 받을 수 있어? 입력이 2K로 길어지면 어떻게 바뀌어?”

이 과제의 답은 **highest measured compliant closed-loop grid point**입니다. 측정하지 않은 사이 값이나 진짜 최대 capacity로 일반화하지 않습니다.

## Part A. 측정 (GPU)

SLO: **p95 TTFT ≤ 500 ms, p95 ITL ≤ 50 ms**

| 실험 | 입력 / 출력 | 초기 closed-loop grid |
|---|---|---|
| A1 | 512 / 256 | 1, 8, 32, 64, 128 |
| A2 | **2048** / 256 | 1, 8, 32, 64, 128 |
| A3 (선택) | 512 / **1024** | 1, 8, 32, 64 |

### A1. 전용 로그로 초기 sweep

수업에서 `stop` → `launch s02_base` 직후 실행한 A1 결과와 `results/s02_base.jsonl`, `logs/server_s02_base.log`를 모두 갖고 있다면 재사용합니다. 앞선 실습과 로그가 섞였거나 원시 JSONL이 없으면 A1도 다시 실행합니다. 초기 sweep와 확장은 같은 서버·전용 로그에서 이어서 실행하고, 반복은 지정한 새 태그의 서버로 분리합니다.

```bash
# A1을 다시 실행할 때만. benchmark output은 append이므로 이전 행을 분리한다.
if [ -f results/s02_base.jsonl ]; then
  mv results/s02_base.jsonl results/s02_base_previous.jsonl
fi
bash common/stop.sh
bash common/launch.sh s02_base
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "1 8 32 64 128" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_base.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

모든 점에서 seed는 7, cache flush와 입력·출력 길이는 같습니다. 완료 요청 수가 맞는지도 확인합니다.

### 확장. 더 높은 점이 실패할 때까지 — 필수

**최고 측정점이 통과하면 그대로 끝내지 않습니다.** 같은 서버·전용 로그에서 grid를 256, 512, …로 늘려 첫 실패점을 찾습니다. 예를 들어 base의 128이 통과했다면 다음을 실행하고 CSV를 다시 만듭니다.

```bash
bash session02_architecture_batching/code/sweep_concurrency.sh \
  base "256" 512 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_base.jsonl --tag base
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_base.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

256도 통과하면 다음 점을 실행합니다. 중간에 낮은 점으로 되돌아가 “실패처럼 보이는 값”을 만들지 않습니다.

### A2. 입력만 2048로 바꿔 같은 절차 적용

A1의 확장이 끝난 뒤 A2를 실행합니다. A2도 위와 같이 최고 측정점이 통과하면 같은 서버·전용 로그에서 더 높은 grid를 추가하고 CSV를 다시 만듭니다.

```bash
bash common/stop.sh
bash common/launch.sh in2k
bash session02_architecture_batching/code/sweep_concurrency.sh \
  in2k "1 8 32 64 128" 2048 256
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_in2k.jsonl --tag in2k
python3 session02_architecture_batching/code/find_capacity.py \
  results/s02_in2k.csv --slo p95_ttft_ms=500 --slo p95_itl_ms=50
```

### 반복. 마지막 통과점과 첫 실패점 — 필수

A1·A2 각각에서 마지막 통과점 `LAST`와 그보다 높은 첫 실패점 `FIRST`를 정하고, **각각을 2회 더** 측정합니다. 반복마다 결과와 서버 로그를 분리해 한 반복의 통과/실패를 다른 반복과 섞지 않습니다. 예시는 H100의 2K 결과였던 32·64이며, 자기 측정값으로 바꿔야 합니다.

```bash
LAST=32
FIRST=64
for rep in 2 3; do
  bash common/stop.sh
  bash common/launch.sh "in2k_r${rep}"
  bash session02_architecture_batching/code/sweep_concurrency.sh \
    "in2k_r${rep}" "$LAST $FIRST" 2048 256
  python3 session02_architecture_batching/code/bench_to_csv.py \
    "results/s02_in2k_r${rep}.jsonl" --tag "in2k_r${rep}"
done
```

A1은 `base_r2`, `base_r3`와 입력 512로 같은 절차를 수행합니다. 세 실행의 p95 값과 통과 여부를 각각 보고하고, 값을 평균 내 한 번만 통과한 점을 안정적인 통과점처럼 숨기지 않습니다. 반복에서 판정이 갈리면 그 불안정성을 답에 포함합니다.

### Open-loop. 소규모 교차 확인 — 필수

A1의 마지막 통과 grid point의 `request_throughput`을 λ*로 읽고, 50%와 100% 두 도착률에서 각 64개 요청을 볼니다. 다음 명령이 CSV에서 두 값을 계산합니다.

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
bash common/launch.sh s02_open
bash session02_architecture_batching/code/sweep_rate.sh \
  open "$RATES" 512 256 64
python3 session02_architecture_batching/code/bench_to_csv.py \
  results/s02_open.jsonl --tag open
bash common/stop.sh
```

두 점의 `request_rate` 대비 `request_throughput`, p95 TTFT·ITL, `max_concurrent_requests`를 표에 적고 `logs/server_s02_open.log`도 제출합니다. 짧은 두 점은 **open-loop 확인이지 최대 open-loop capacity 측정이 아닙니다.** 완료율이 도착률을 따라가지 못하거나 반복 판정이 갈리면 그대로 보고합니다.

### 로그 요약

```bash
python3 common/logparse.py logs/server_s02_base.log > results/s02_base_log_summary.txt
python3 common/logparse.py logs/server_in2k.log > results/s02_in2k_log_summary.txt
python3 common/logparse.py logs/server_s02_open.log > results/s02_open_log_summary.txt
```

원시 `server_s02_base.log`, `server_in2k.log`, 반복 로그, `server_s02_open.log`를 모두 제출합니다. 요약 텍스트만으로 원시 로그를 대신하지 않으며, 앞선 실습이 섞인 `server_baseline.log`를 A1 대조 로그로 쓰지 않습니다.

## Part B. 분석

1. **그래프 2장**
   - 동시성 → output throughput (A1·A2, A3을 실행했다면 추가)
   - output throughput → p95 TTFT (점마다 동시성 표시)
2. **판정 표**: 실험별 마지막 통과 grid point와 그 throughput, 첫 실패점과 실패한 SLO, 두 점의 3회 측정값을 씁니다.
3. **Open-loop 표**: 두 도착률, 완료율, p95 TTFT·ITL, 최대 동시 요청과 짧은 실행의 한계를 씁니다.
4. **팀장 답변 3–5문장**: “이 grid에서 관측한 최고 통과점은…”으로 시작하고, 사용자당 요청 패턴과 반복 변동, open-loop 확인 결과를 포함합니다.
5. **2K 효과**: 가능한 원인 두 가지를 **짝이 맞는 원시 서버 로그**와 대조합니다. 긴 prefill이 기존 decode를 미루는지, `#queue-req`가 언제 커지는지 확인합니다.
6. `token usage`는 `(capacity − available − evictable) / capacity`에 해당하는 **non-evictable/live 사용량**입니다. available과 evictable이 제외되므로 전체 radix cache 점유율이 아니며, 낮은 usage와 queue를 함께 볼 때 KV 고갈 단독 설명을 단정하면 안 됩니다.
7. 선택 A3은 `request_throughput`, `output_throughput`, 평균 E2E를 함께 읽고 Little's law `L = λW`로 설명합니다. 정상 상태의 평균값을 사용하고 median E2E를 평균처럼 대입하지 않습니다.

## Part C. 아키텍처 다이어그램 (GPU 불필요)

“`POST /generate` 하나가 들어와 첫 token이 클라이언트에 도착하기까지”를 그리세요 (손그림, draw.io, Mermaid 모두 OK).

- 프로세스 경계 3개 (TokenizerManager / Scheduler / DetokenizerManager)와 통신 방식
- **직접 따라가 본 함수 세 개**와 각 함수의 역할 ([코드 지도](../docs/code_map.md)에서 시작)
- **TTFT 구간**과 **ITL 구간**
- `get_next_batch_to_run`이 prefill과 decode 중 무엇을 고르는지 한 줄

## 채점 기준 (10점)

| 항목 | 점수 | 기준 |
|---|---:|---|
| 측정 재현성 | 2 | 명령, env.txt, 원시 JSONL, **실험별 원시 서버 로그** |
| grid 확장·반복·open-loop | 2 | 더 높은 실패점, 통과/실패점 3회 판정, 소규모 open-loop 확인 |
| closed-loop 판정 | 2 | 최고 **측정** 통과 grid point와 첫 실패를 SLO로 정확히 산출하고 capacity를 과장하지 않음 |
| 2K 메커니즘 | 1 | 짝이 맞는 로그와 live token usage 정의로 두 가지를 설명 |
| 아키텍처 다이어그램 | 2 | 함수 이름과 TTFT/ITL 구간 |
| GPU 기록 | 1 | 실제 시간·비용 |

## 다음 회차 발표

서로 다른 최고 통과 grid point가 나온 2–3명을 고릅니다. workload seed, grid, 반복 변동, 로그 범위, open-loop 결과 중 무엇이 차이를 만들었는지 토론합니다.
