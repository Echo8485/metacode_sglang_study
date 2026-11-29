# Session 6 실습 — 반복·프로파일·지표·비용
> **2시간 수업 기준:** 필수 1·2·4·6 / 선택 3, 5

> 실습 55분 (2시간 수업 기준) / 목표 GPU 예산 약 $0.8(4090 소요 시간은 미검증) / 결과물: `results/s06_*.csv`, `results/s06_trace_*.txt`, Perfetto 스크린샷
> 남은 시간은 최종 프로젝트 첫 실험(작은 규모 리허설)에 씁니다.

| # | 실습 | 시간 |
|---|---|---|
| 0 | 준비 | 실습 직전 |
| 1 | 같은 실험 3번: 노이즈는 얼마나 큰가 ⭐ | 12분 |
| 2 | torch profiler로 decode step 들여다보기 ⭐ | 18분 |
| 3 | Prometheus metrics로 서버 상태 보기 | 8분 |
| 4 | $/1M tokens 계산 | 7분 |
| 5 | 최종 프로젝트 리허설 (작은 설정으로 스크립트가 끝까지 도는지) | 15분 |
| 6 | 정리 & Terminate | 5분 |

## 0. 준비

```bash
cd /workspace && git clone --branch main https://github.com/mlleo/metacode_sglang_study.git && cd metacode_sglang_study
bash common/setup_pod.sh
```

---

## 1. 같은 실험 3번 ⭐ (12분)

```bash
bash common/launch.sh rep
for i in 1 2 3; do
  python3 common/loadgen.py --num 64 --input-len 512 --output-len 256 --concurrency 16 \
    --flush --seed 42 --tag c16 --out results/s06_rep.csv
  python3 common/loadgen.py --num 256 --input-len 512 --output-len 256 --concurrency 64 \
    --flush --seed 42 --tag c64 --out results/s06_rep.csv
done
python3 session06_benchmark_production/code/repeat_stats.py results/s06_rep.csv --group tag
```

- throughput과 p99 TTFT에서 `±` 뒤의 값은 각각 평균의 몇 %인가요? 출력의 괄호는 신뢰구간의 반폭을 평균으로 나눈 값입니다.
- seed를 42로 고정했으므로 같은 랜덤 prompt를 반복합니다. `--flush`로 cache 재사용은 통제하고, 이 실습의 변동은 **같은 workload의 순수 실행 반복성**으로 해석합니다. seed를 바꾸면 workload 변동까지 섞이므로 별도 실험으로 표시하세요.
- 설정별 `±`만으로 A/B 효과를 판정하지 않습니다. 같은 seed/profile에서 실행한 두 arm의 `runs.csv`가 있다면 아래처럼 **candidate − baseline**의 짝별 차이 CI를 계산합니다.

  ```bash
  python3 session06_benchmark_production/code/repeat_stats.py results/final/runs.csv \
    --group config --baseline baseline --candidate mine --pair-by profile,seed \
    --metrics output_tok_per_s,ttft_ms_p95
  ```

  각 pair의 차이, 평균 차이, 95% CI를 출력하며 중복·누락 pair는 오류로 거부합니다. CI가 0을 포함하면 이 데이터만으로 방향을 정하기 어렵습니다.
- 옆 사람(다른 Pod, 같은 4090)과 c16 평균 throughput을 비교해 보세요. 호스트 간 차이는 반복 내 차이보다 큰가요?

프로파일 실습은 서버를 새로 시작합니다. `bash common/stop.sh`로 반복 측정 서버부터 끄세요.

---

## 2. torch profiler로 decode step 들여다보기 ⭐ (18분)

**예측 먼저:** 동시성 1과 32에서 GPU busy %는? CUDA graph를 끄면?

**하드웨어 통제 규칙:** 비교 표의 c1·c1_nograph·c32는 모두 같은 GPU/호스트/버전에서 만들어야 합니다. 학생 4090의 c1과 강사 H100의 나머지를 섞으면 backend와 하드웨어 차이가 graph/batch 효과에 섞입니다.

```bash
# 경로 A: 자신의 4090 set을 만드는 경우 — 같은 Pod에서 세 개를 모두 실행
bash session06_benchmark_production/code/profile_decode.sh c1 1
bash session06_benchmark_production/code/profile_decode.sh c1_nograph 1 --cuda-graph-backend-decode disabled
bash session06_benchmark_production/code/profile_decode.sh c32 32
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py "profiles/${tag}" --stage decode \
    | tee "results/s06_trace_${tag}.txt"
done
```

시간을 아끼려면 **경로 B: 제공 H100 set 세 개만** 비교합니다. 이 경우 자신의 c1을 따로 만들었더라도 H100 표에 넣지 않고 별도 replication으로 보고합니다. 제공 set은 같은 H100 80GB·SGLang 0.5.23·Qwen3-1.7B 환경에서 만들었습니다.

```bash
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py \
    "docs/worked-results/data/s06_${tag}-DECODE.trace.json.gz" \
    | tee "results/s06_trace_h100_${tag}.txt"
done
```

각 스크립트는 profiler를 시작하기 전에 같은 batch·shape의 warm load를 끝냅니다. 첫 요청/JIT 비용이 아니라 warm 상태의 10 step을 비교하세요.

| set(GPU) | tag | GPU busy % | gemm % | attention % | 상위 커널 1위 |
|---|---|---:|---:|---:|---|
| | c1 | | | | |
| | c32 | | | | |
| | c1_nograph | | | | |

그다음 `-DECODE.trace.json.gz` 파일 하나를 `run.*` 디렉터리에서 로컬로 복사하고 <https://ui.perfetto.dev>에 끌어다 놓으세요. 비교 자료가 있다면 graph OFF trace부터 읽습니다.

- GPU 줄에서 커널 사이의 **빈칸**을 찾으세요. c1_nograph에서 더 넓은가요?
- CPU 줄에서 `cudaLaunchKernel`이 촘촘히 찍힌 구간과, `cudaGraphLaunch` 한 번으로 끝나는 구간(c1)을 비교하세요.
- c32에서 attention 비중이 c1보다 커졌나요? (Session 5의 `KV%`와 같은 이야기)

> trace 파일은 수십 MB일 수 있습니다. 제출에는 요약과 Perfetto 스크린샷만 넣습니다. 스크린샷을 나중에 찍을 계획이면 Pod를 종료하기 전에 decode trace 하나를 따로 내려받으세요.

---

## 3. Prometheus metrics (8분)

```bash
bash common/launch.sh metrics --enable-metrics
python3 common/loadgen.py --num 4 --input-len 1024 --output-len 32 --concurrency 4 \
  --warmup 0 --tag metrics_warm --out results/s06_metrics_warm.csv
python3 session06_benchmark_production/code/metrics_probe.py \
  --snapshot results/s06_metrics_before.json
python3 session06_benchmark_production/code/metrics_probe.py --watch 2 &
WATCH_PID=$!
python3 common/loadgen.py --num 96 --input-len 1024 --output-len 256 --concurrency 32 \
  --warmup 0 --tag m --out results/s06_metrics.csv
kill "$WATCH_PID"; wait "$WATCH_PID" 2>/dev/null || true
python3 session06_benchmark_production/code/metrics_probe.py \
  --before results/s06_metrics_before.json --snapshot results/s06_metrics_after.json \
  | tee results/s06_metrics_interval.txt
curl -s localhost:30000/metrics | grep -E "^sglang:(num_running_reqs|token_usage|cache_hit_rate)" | head
bash common/stop.sh
```

- 부하 중 `num_running_reqs`, `token_usage`가 로그(`Decode batch`)의 값과 같은가요?
- pre snapshot은 별도 warm load 뒤에 찍고, 측정 loadgen은 `--warmup 0`이므로 delta와 CSV가 같은 96개 요청을 가리킵니다. 마지막 출력은 counter와 histogram bucket을 **post − pre**로 뺀 값입니다. gauge만 post 시점 값입니다. 서버를 재시작하면 counter가 리셋되므로 같은 서버의 snapshot끼리만 빼세요.
- `/metrics`에는 `is_streaming` 등 label별 series가 있습니다. `metrics_probe.py`는 같은 histogram 이름의 bucket을 `le`별로 모두 합산하므로, 측정 구간에 다른 요청을 보내지 마세요. streaming만 따로 분석하려면 label을 버리지 않는 별도 parser가 필요합니다.
- 이 **구간** `/metrics` TTFT p50과 loadgen이 클라이언트에서 잰 `ttft_ms_p50`(CSV)을 비교하세요. 누적 전체 histogram이나 health·warm-up이 섞인 값과 비교하면 안 됩니다. bucket 보간 오차와 서버 밖 비용도 적으세요.

---

## 4. $/1M tokens (7분)

RunPod 콘솔에서 **지금 쓰고 있는 Pod의 시간당 가격**을 확인하고, 지난 회차 결과로 계산합니다.

```bash
# Session 2의 동시성 sweep (bench_to_csv 결과)
python3 session06_benchmark_production/code/cost_calc.py results/s02_base.csv --usd-per-hour 0.59 \
  --throughput output_throughput --load max_concurrency --slo p95_ttft_ms=500 --slo p95_itl_ms=50
# 위 처리량으로 동작하는 시간 비율 30% 가정
python3 session06_benchmark_production/code/cost_calc.py results/s02_base.csv --usd-per-hour 0.59 \
  --throughput output_throughput --load max_concurrency --slo p95_ttft_ms=500 --slo p95_itl_ms=50 --utilization 0.3
```

(지난 결과가 Pod에 없다면 로컬에서 실행하면 됩니다 — GPU 불필요)

- 표에서 전체 최저 비용과 두 지연 기준을 모두 만족한 최저 비용을 비교하세요. 처리하는 시간 비율만 30%로 바꾸면 선택도 달라지나요?
- Session 5의 FP8 결과(`s05_quant.csv`)로 같은 계산을 하면 얼마나 싸지나요? **CSV schema가 다르므로 열 이름을 명시해야 합니다.**

  ```bash
  python3 session06_benchmark_production/code/cost_calc.py results/s05_quant.csv --usd-per-hour 0.59 \
    --throughput output_tok_per_s --load concurrency \
    --slo ttft_ms_p95=500 --slo itl_ms_p95=50
  ```

  `output_throughput/max_concurrency/p95_*`는 Session 2 official-benchmark CSV의 이름이고, Session 5 loadgen CSV는 `output_tok_per_s/concurrency/ttft_ms_p95/itl_ms_p95`입니다. 잘못된 열 이름으로 나온 오류를 지우고 계산하지 마세요.

---

## 5. 최종 프로젝트 리허설 (15분)

배정된 프로젝트 트랙을 [실행 가이드](../final_projects/README.md)의 `pilot` profile로 실행합니다. 아래의 `mixed`는 본인 트랙으로 바꿉니다. 서버가 닫히고 원시 결과까지 생기는지 확인하세요.

```bash
python3 final_projects/run.py mixed --profiles pilot --out results/final/lab6-mixed
python3 final_projects/analyze.py results/final/lab6-mixed
```

별도 프로젝트 본 실험은 [5–8주차 일정](final_project.md)을 따릅니다.

## 6. 정리 & Terminate

```bash
bash common/stop.sh
tar czf s06_$(date +%m%d).tgz results logs
```

다운로드 → **Terminate** → 사용 기록. 남은 크레딧을 확인하고 최종 프로젝트 예산을 정하세요.
