# Session 6 worked example — 반복·trace·구간 metrics·비용

> **모든 비교 trace와 수치는 H100 참고 결과입니다. 학생 RTX 4090 측정값이 아닙니다.**

## 0. 환경과 공정한 비교 규칙

- NVIDIA H100 80GB HBM3 1장, SGLang 0.5.23, Qwen3-1.7B BF16에서 실행했습니다.
- 아래 c1·c1_nograph·c32는 **같은 H100 환경의 한 set**입니다. 학생이 자신의 4090에서 c1만 만들고 H100 c32/c1_nograph와 비교하면 graph·batch 효과에 하드웨어/backend 차이가 섞입니다. 학생 set은 세 trace를 모두 같은 Pod에서 만들고 별도 replication 표로 제출하세요.
- 학생 기준 장비는 RTX 4090 24GB와 총 $20 예산입니다. 4090의 latency, throughput, GPU busy, SLO 통과 지점, 소요 시간·비용은 검증되지 않았습니다.
- 결과 파일의 요청 수·완료 수·CSV schema와 출력 hash는 확인했습니다. Perfetto UI는 시각 검수하지 않았습니다.

## 1. 반복: 설정별 CI와 평균 차이 CI를 구분

### 현재 실습 workload와 예측

동시성 16은 요청 64, 동시성 64는 요청 256으로 `N=4C`입니다. 입력 512·출력 256·seed 42를 고정하고 매번 cache를 비운 뒤 세 번 실행합니다. **예측:** throughput의 상대 CI 반폭보다 실행마다 소수 요청에 민감한 p99 TTFT의 상대 CI 반폭이 클 것입니다.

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

### Fixed-seed H100 재측정

| 동시성 | output tok/s 평균 ± CI 반폭 | p99 TTFT 평균 ± CI 반폭 (ms) |
|---:|---:|---:|
| 16 | 5,336.1 ± 23.2 | 51.4 ± 2.3 |
| 64 | 12,594.8 ± 70.3 | 175.5 ± 17.1 |

c16의 throughput 반폭은 평균의 0.4%, p99 TTFT는 4.6%였습니다. c64도 각각 0.6%와 9.8%로, 예측처럼 tail 지표의 상대 반폭이 더 컸습니다. p99는 각 실행의 요청에서 먼저 구한 뒤 실행 값 세 개를 비교했습니다. 여러 실행의 요청을 한데 섞어 p99를 만들지 않았습니다. [실행별 CSV](data/s06_rep_verified.csv) · [repeat_stats 출력](data/s06_repeat_stats_verified.txt)

세 실행 모두 seed 42와 cache flush를 사용했으므로 같은 workload의 실행 반복성입니다. n=3 CI가 작아 보여도 다른 Pod·GPU·시간대의 환경 변동까지 대표하지는 않습니다.

### A/B는 candidate − baseline의 짝별 차이

```bash
python3 session06_benchmark_production/code/repeat_stats.py results/final/runs.csv \
  --group config --baseline baseline --candidate mine --pair-by profile,seed \
  --metrics output_tok_per_s,ttft_ms_p95
```

도구는 중복·누락 pair를 거부하고 각 pair의 차이와 평균 차이의 95% t CI를 출력합니다. 설정별 CI가 겹치는지는 차이의 검정이 아닙니다.

H100 prefix paired rehearsal에서는 `lpm − baseline`의 output tok/s 차이가 평균 +241.12, 95% CI `[+11.61,+470.62]`였지만 p95 TTFT 차이도 **+94.90 ms `[+11.72,+178.07]`로 나빠졌습니다.** 처리량 개선만 보고 승자라고 부를 수 없는 tradeoff입니다. profile별로는 standard TTFT +23.19 ms, stress +166.61 ms였습니다. [새 도구의 실제 paired 출력](data/s06_repeat_stats_paired.txt)

## 2. Decode trace: 한 하드웨어 set에서 mechanism 확인

### workload와 예측

프로파일 부하는 입력 256·출력 128, 동시성 1·32, decode 10 step입니다. **예측:** graph OFF batch 1에서 GPU 이벤트 사이 빈칸과 CPU `cudaLaunchKernel`이 늘고, batch 32에서는 attention 비중이 커질 것입니다.

```bash
# 학생 4090 replication: 같은 Pod에서 세 개를 모두 실행
bash session06_benchmark_production/code/profile_decode.sh c1 1
bash session06_benchmark_production/code/profile_decode.sh c1_nograph 1 --cuda-graph-backend-decode disabled
bash session06_benchmark_production/code/profile_decode.sh c32 32
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py "profiles/${tag}" --stage decode \
    | tee "results/s06_trace_${tag}.txt"
done

# 제공 H100 set만 로컬에서 다시 요약할 때
for tag in c1 c1_nograph c32; do
  python3 session06_benchmark_production/code/trace_summary.py \
    "docs/worked-results/data/s06_${tag}-DECODE.trace.json.gz" \
    | tee "results/s06_trace_h100_${tag}.txt"
done
```

현재 `profile_decode.sh`는 profiler 시작 전에 같은 batch·shape의 warm load를 완료합니다. 아래는 이 절차로 다시 녹화한 같은 H100 set입니다.

| trace 요약 | decode batch | CUDA graph | GPU busy | GEMM 비중 | attention 비중 |
|---|---:|---|---:|---:|---:|
| [c1](data/s06_trace_ready_c1.txt) | 1 | ON | 62.2% | 71.7% | 12.8% |
| [c1_nograph](data/s06_trace_ready_c1_nograph.txt) | 1 | OFF | 7.4% | 71.1% | 11.9% |
| [c32](data/s06_trace_ready_c32.txt) | 32 | ON | 47.3% | 58.6% | 24.2% |

1. Perfetto에서 `step[DECODE bs=1]` 또는 `step[DECODE bs=32]`를 찾고 Scheduler CPU 트랙과 같은 시간의 GPU stream을 봅니다. 제출용 요약 외에 필요한 decode trace 하나는 Pod 종료 전 남겨야 합니다.
2. batch 1의 GPU 이벤트 합은 ON 21.4 ms, OFF 21.5 ms로 비슷하지만 관측 범위는 34.2→292.3 ms로 늘었습니다. GPU 이벤트 밖 시간이 커졌다는 증거입니다. 짧은 캡처의 7.4%를 평소 서버 GPU 사용률로 일반화하면 안 됩니다.
3. attention 합산 비중은 batch 1의 12.8%에서 batch 32의 24.2%로 늘었습니다. 분류는 커널 이름 기반 추정입니다. 카테고리 비중은 겹친 이벤트도 각각 더하지만 GPU busy는 겹침을 한 번만 셉니다.
4. 세 trace 모두 profiler 전 warm load를 마쳤으므로 첫 요청/JIT를 이 비교의 원인으로 돌리지 않습니다. 다만 10 step의 짧은 구간이며 4090에서 같은 비율이 나온다고 기대하지 않습니다.

표는 전체 10-step 캡처의 요약입니다. Perfetto 파일은 실제 다섯 번째 decode step 한 개를 읽기 쉽게 발췌했습니다. GPU 이벤트·CUDA 호출·step 표시가 남아 있어 CPU–GPU 시간축을 비교할 수 있습니다. Graph ON 파일을 열면 겹친 이벤트가 별도 줄에 표시될 수 있습니다. 줄의 위치보다 이벤트의 시작과 종료 시각을 비교하세요. Python 호출 스택까지 보고 싶다면 [실습 2](../../session06_benchmark_production/lab.md)를 실행해 전체 trace를 사용합니다.

## 3. Prometheus: 누적 값이 아니라 부하 구간

현재 워크플로는 부하 전후 snapshot을 저장하고 bucket/counter를 뺍니다.

```bash
bash common/launch.sh metrics --enable-metrics
python3 common/loadgen.py --num 4 --input-len 1024 --output-len 32 --concurrency 4 \
  --warmup 0 --tag metrics_warm --out results/s06_metrics_warm.csv
python3 session06_benchmark_production/code/metrics_probe.py --snapshot results/s06_metrics_before.json
python3 common/loadgen.py --num 96 --input-len 1024 --output-len 256 --concurrency 32 \
  --warmup 0 --tag m --out results/s06_metrics.csv
python3 session06_benchmark_production/code/metrics_probe.py \
  --before results/s06_metrics_before.json --snapshot results/s06_metrics_after.json \
  | tee results/s06_metrics_interval.txt
bash common/stop.sh
```

별도 warm load 뒤 pre snapshot을 찍고 측정 loadgen은 `--warmup 0`으로 실행하므로 delta와 CSV가 같은 96개 요청을 가리킵니다. counter와 histogram bucket은 post−pre이고 gauge는 post 시점 값입니다. 서버 재시작으로 counter가 리셋되면 다른 snapshot과 빼지 않습니다. 서버 histogram과 client CSV를 비교할 때는 같은 요청 구간인지, bucket 보간 오차, 서버 밖 HTTP/detokenize/client 비용을 확인합니다.

실제 H100 구간 측정에서는 96개 요청, prompt 98,304 token, generation 24,576 token이 post−pre로 정확히 남았습니다. 서버 histogram은 TTFT p50≈50 ms·p99≈99 ms, ITL p50≈3.3 ms·p99≈6.0 ms였고 client CSV는 TTFT p50 34.86 ms·p99 45.13 ms, ITL p50 3.896 ms·p99 5.261 ms였습니다. 특히 TTFT의 넓은 bucket 선형 보간이 client 값과 다를 수 있음을 보여 줍니다. [구간 출력](data/s06_metrics_fixed_interval.txt) · [client CSV](data/s06_metrics_fixed.csv) · [before](data/s06_metrics_fixed_before.json) · [after](data/s06_metrics_fixed_after.json)

첫 실행에서는 `is_streaming="false"`와 `"true"` 두 histogram series의 label을 버려 bucket이 서로를 덮어쓰고 fake negative delta가 발생했습니다. 현재 parser는 `_count`·`_sum`과 같은 방식으로 같은 `le`의 bucket을 series 전체에서 합산합니다. 이 버그를 재현하는 두-series CPU test와 위 실측으로 수정을 확인했습니다.

## 4. 비용: schema·SLO·활용률을 함께 기록

Session 2 CSV와 Session 5 loadgen CSV는 열 이름이 다릅니다.

```bash
# Session 2 official-benchmark schema
python3 session06_benchmark_production/code/cost_calc.py docs/worked-results/data/s02_base_verified.csv \
  --usd-per-hour 0.59 --throughput output_throughput --load max_concurrency \
  --slo p95_ttft_ms=500 --slo p95_itl_ms=50
python3 session06_benchmark_production/code/cost_calc.py docs/worked-results/data/s02_base_verified.csv \
  --usd-per-hour 0.59 --throughput output_throughput --load max_concurrency \
  --slo p95_ttft_ms=500 --slo p95_itl_ms=50 --utilization 0.3

# Session 5 loadgen schema
python3 session06_benchmark_production/code/cost_calc.py docs/worked-results/data/s05_quant.csv \
  --usd-per-hour 0.59 --throughput output_tok_per_s --load concurrency \
  --slo ttft_ms_p95=500 --slo itl_ms_p95=50
```

[512-token CSV](data/s02_base_verified.csv)에서 p95 TTFT≤500 ms·p95 ITL≤50 ms를 적용하면 예시 단가 $0.59/h, 동시성 128의 16,163.8 output tok/s로:

```text
100% 활용: 0.59 × 1,000,000 / (3600 × 16163.8) = $0.0101 / 1M output tokens
 30% 활용: 위 값 / 0.3                              = $0.0338
```

모든 행에 같은 가동 비율을 적용했으므로 이 표 안에서는 최저 비용 순위가 바뀌지 않습니다. 동시성 128은 세 반복에서 통과했고 256은 실패했지만, 여전히 이 grid의 highest measured compliant point이지 모든 workload의 용량 한계는 아닙니다. Session 5 비용 출력에서는 예시 단가 기준 FP8 weight·c64가 $0.0120으로 가장 낮았지만, 이것도 해당 H100 workload의 한 번 실행과 SLO 안에서만의 비교입니다. [S2 비용](data/s06_cost_base_verified.txt) · [30% 활용](data/s06_cost_base_util03_verified.txt) · [S5 양자화 비용](data/s06_cost_quant.txt)

## 5. 최종 프로젝트 형식: 예측→짝별 차이→한계

**질문.** 같은 GPU에서 입력만 512→2,048로 늘리면 동시성 8의 p95 TTFT와 출력 처리량은 어떻게 달라지는가?

**가설.** 긴 prefill로 p95 TTFT는 두 배 이상 늘고 출력 처리량은 10% 이상 줄 것으로 예상했습니다.

**workload.** Qwen3-1.7B BF16, 출력 256, 동시성 8, 요청 32개(`N=4C`)를 고정했습니다. seed 1·2·3마다 짧은 입력과 긴 입력을 짝지어 실행하고 모두 완료했습니다. 이 실험은 workload 자체를 바꾸는 비교이므로 두 입력의 text가 같다고 요구하지 않습니다. lossless 최적화 후보는 허용 flag 검사·raw text/hash 무결성·입력 짝 검증과 함께 numerical-divergence 수치를 별도로 보고해야 합니다.

작은 리허설에서는 요청 16개로 바꿔 두 설정의 파일이 만들어지는지부터 확인했습니다. [리허설 CSV](data/s06_project_pilot.csv)

| 지표 | 입력 512 평균 | 입력 2,048 평균 | 짝별 차이 평균 (긴−짧은) | 차이의 95% CI |
|---|---:|---:|---:|---:|
| p95 TTFT (ms) | 31.49 | 95.56 | +64.07 | [+61.17, +66.98] |
| output tok/s | 2,975.37 | 2,338.48 | −636.89 | [−645.15, −628.63] |

아래 명령으로 p95 TTFT와 출력 처리량 그래프를 각각 그립니다. 한 선이 같은 seed의 두 실행을 잇습니다. 표의 평균을 보기 전에 세 선이 같은 방향인지, 유난히 큰 차이가 한 seed에 몰렸는지 봅니다.

**해석.** seed별 p95 TTFT 차이는 +62.91, +64.06, +65.25 ms였습니다. 지연은 약 3배, 처리량은 약 21% 감소해 가설과 같은 방향이었습니다. Session 2의 `#new-token`·큐 집계는 prefill 부하 설명과 맞지만, 이 실험만으로 원인별 시간을 분해한 것은 아닙니다. 다음에는 실행 순서를 교대로 바꾸고 extend trace로 prefill을 직접 비교합니다.

[본 측정 CSV](data/s06_project.csv) · [실행 스크립트](project/run.sh) · [짝별 차이 계산](project/analyze.py)

```bash
# GPU Pod의 저장소 루트
bash common/setup_pod.sh
bash docs/worked-results/project/run.sh results/my_project.csv

# CSV를 받은 로컬 저장소
python3 docs/worked-results/project/analyze.py results/my_project.csv
```
