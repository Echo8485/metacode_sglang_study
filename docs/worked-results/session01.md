# 1. 첫 요청과 추론 시간

> **하드웨어 경계:** 아래 latency·throughput·메모리는 2026-11-29 H100 SXM 80GB 1장, SGLang 0.5.23, Qwen3-1.7B BF16 실행입니다. RTX 4090 학생 실행 시간, 성능, 자동 KV pool 크기, SLO와 $0.9 과제 예산은 검증하지 않았습니다. 4090 숫자는 별도로 “가정에 따른 손계산”이라고 표시했습니다.

## 질문과 예측

질문은 “같은 모델이라도 prefill·decode·batch·서버 경로 중 무엇이 시간을 바꾸는가”입니다. 측정 전에는 다음처럼 적을 수 있습니다. 이 표의 예측은 결과가 아니라 학생이 자기 숫자로 바꿔 쓰는 예시입니다.

| 예측 | 확인할 측정 |
|---|---|
| batch 1→32에서 HF decode step은 32배보다 적게 늘고 처리량은 batch에 가깝게 늘 것이다 | `decode_step_ms_p50`, `decode_tok_per_s` |
| 입력 128→2048에서는 prefill·TTFT가 커지고 후속 decode step은 덜 바뀔 것이다 | `experiment=inlen`, `ttft_ms_p50` |
| HF `generate()`와 SGLang 중 어느 쪽이 빠른지는 같은 batch·입출력 길이로 재야 한다 | 두 CSV의 `batch_makespan_s`, `output_tok_per_s` |

## Workload 분석

| 실험 | 고정 조건 | 바꾼 조건 | 완료 조건·반복 |
|---|---|---|---|
| HF 수동 batch | 입력 512, 출력 64, cache ON | batch 1·8·32 | shape별 warmup 후 1회 |
| HF 수동 inlen | batch 1, 출력 64 | 입력 128·512·2048 | shape별 warmup 후 1회 |
| HF `generate()` | 입력 512, 출력 64, greedy, KV ON | batch 1·8·32 | batch makespan 3회 중앙값 |
| SGLang 같은 workload | HF와 같은 batch·입출력, 매회 cache flush | batch 1·8·32 | batch makespan 3회 중앙값, 요청당 64 token 검사 |
| SGLang 입력 길이 | 동시성 1, 출력 8, 요청 3개, 매회 flush | 입력 128·512·2048 | 길이별 요약 1행 |

HF 수동 batch는 **후속 decode forward 63번**만 처리량에 넣습니다. HF `generate()`와 SGLang은 prefill과 출력 64개 전체 완료를 포함합니다. SGLang batch는 요청이 동시에 도착하는 closed-loop이며, 제각각 도착하는 서비스 workload는 Session 2에서 다룹니다.

## 정확한 재현 명령

학생 기본 명령은 [실습](../../session01_fundamentals/lab.md)과 [과제](../../session01_fundamentals/assignment.md)에 있습니다. H100 아카이브는 모델 경로 `/group-volume/Qwen3-1.7B`를 사용했고, 아래는 그 경로와 H100 대역폭을 명시한 재현 명령입니다.

```bash
# 1) HF 수동 prefill/decode. 서버는 꺼 둔다.
bash common/stop.sh
MODEL=/group-volume/Qwen3-1.7B python3 \
  session01_fundamentals/code/manual_decode.py \
  --out-len 64 --bw-gbs 3350 --out results/s01_manual.csv

# 2) 공정한 엔진 비교의 HF 쪽. 같은 batch·입출력·반복을 쓴다.
MODEL=/group-volume/Qwen3-1.7B python3 \
  session01_fundamentals/code/hf_generate_baseline.py \
  --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
  --out results/s01_hf.csv

# 3) SGLang 쪽. 요청 수와 completion_tokens=64를 검사한다.
MODEL=/group-volume/Qwen3-1.7B bash common/launch.sh s01_compare
python3 session01_fundamentals/code/sglang_same_workload.py \
  --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
  --out results/s01_sglang.csv

# 4) 입력 길이별 클라이언트 TTFT.
for n in 128 512 2048; do
  python3 common/loadgen.py --num 3 --concurrency 1 --flush \
    --input-len "$n" --output-len 8 \
    --tag "s01_${n}" --out results/s01_ttft_vs_inlen.csv
done
python3 common/logparse.py logs/server_s01_compare.log \
  > results/s01_compare_log_summary.txt
bash common/stop.sh

# 5) 서로 다른 CSV schema를 그래프 입력으로 변환하고 그린다.
python3 session01_fundamentals/code/prepare_plots.py \
  --manual results/s01_manual.csv --hf-generate results/s01_hf.csv \
  --sglang results/s01_sglang.csv --ttft results/s01_ttft_vs_inlen.csv \
  --out-dir results/s01_plots
python3 common/plot.py results/s01_plots/s01_plot_batch.csv \
  --x batch --y tokens_per_s,batch_makespan_s --group scope --logx \
  --out figures/s01_engines.png
python3 common/plot.py results/s01_plots/s01_plot_input.csv \
  --x input_len --y ms --group scope --logx --out figures/s01_input_ttft.png
```

## 원시 근거

- 측정 요약: [HF 수동 CSV](data/s01_manual.csv) · [HF generate CSV](data/s01_hf.csv) · [SGLang CSV](data/s01_sglang.csv) · [입력별 TTFT CSV](data/s01_ttft_vs_inlen.csv)
- 위 CSV에서 생성한 그래프 입력: [batch](data/s01_plot_batch.csv) · [input](data/s01_plot_input.csv)
- [plot_examples.sh](plot_examples.sh)로 같은 그림을 다시 만들 수 있습니다.

`batch_makespan_s`는 batch의 마지막 요청 완료까지입니다. 개별 요청 E2E가 아닙니다. HF는 모델 로딩·입력 ID 생성을 뺀 `generate()` 직전→GPU 완료, SGLang은 클라이언트 제출→마지막 HTTP 응답입니다. `prepare_plots.py`는 두 엔진의 `batch/in_len/out_len` 조합이 같은지 검사합니다.

## 계산과 H100 결과

### 엔진 전체 완료 시간 — 공정한 비교

| batch | HF makespan (s) | HF output tok/s | SGLang makespan (s) | SGLang output tok/s | SGLang/HF 처리량 비율 |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.951 | 67.3 | 0.151 | 423.5 | 6.29× |
| 8 | 0.930 | 550.5 | 0.194 | 2,643.0 | 4.80× |
| 32 | 1.096 | 1,868.6 | 0.309 | 6,620.5 | 3.54× |

계산은 `output_tok_per_s = batch × 64 / batch_makespan_s`입니다. 예를 들어 HF batch 1은 `64 / 0.951 ≈ 67.30 tok/s`입니다. 처리량 비율은 표의 두 측정값을 나눈 것으로, 반복 차이의 신뢰구간이 아닙니다. 이 H100 실행에서는 SGLang이 더 빨랐지만 SGLang에는 HTTP가 포함되고 HF에는 없으므로 “커널만 6.29배”라는 뜻은 아닙니다.

### HF 수동 decode — 단계별 메커니즘

| batch | H100 decode p50 (ms/step) | H100 decode 처리량 (tok/s) |
|---:|---:|---:|
| 1 | 41.62 | 24.8 |
| 8 | 41.74 | 196.8 |
| 32 | 42.22 | 768.2 |

`41.62→42.22 ms`인 동안 처리량은 `24.8→768.2 tok/s`입니다. 한 forward에서 다음 token을 만드는 요청 수가 늘었고 step 시간은 거의 그대로였습니다. H100 대역폭 3,350 GB/s와 weight 3.44 GB의 단순 하한은 약 `3.44 GB / 3350 GB/s = 1.03 ms`입니다. 실제 eager step에는 attention, sampling, Python·launch와 동기화가 더해지므로 하한을 예상 latency로 쓰면 안 됩니다.

### 입력 길이

| 입력 token | H100 HF prefill (ms) | H100 SGLang TTFT p50 (ms) |
|---:|---:|---:|
| 128 | 18.57 | 7.57 |
| 512 | 14.53 | 7.59 |
| 2048 | 22.82 | 14.57 |

SGLang TTFT에는 요청 준비·대기·prefill·detokenize·HTTP가 포함됩니다. HF prefill은 GPU forward만입니다. HF의 128→512 순서나 길이별 SGLang 요청 세 개의 작은 차이는 한 번의 실행으로 일반화하지 않고, 같은 shape를 반복해 확인합니다.

### RTX 4090 가정 손계산 — H100 실측 아님

`KV bytes/token = 2 × layers × kv_heads × head_dim × 2`이므로 Qwen3-1.7B는 `2 × 28 × 8 × 128 × 2 = 114,688 B = 112 KiB`입니다. 4090 24 GiB, `mem_fraction_static=0.7`, BF16 weight를 가정한 기존 과제 계산은 다음과 같습니다.

| 모델 | layers | Q / KV heads | head dim | KV (KiB/token) | weight (GiB) | 4,096-token 요청 수 상한 추정 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-1.7B | 28 | 16 / 8 | 128 | 112 | 3.204 | 31 |
| Qwen3-8B | 36 | 32 / 8 | 128 | 144 | 15.274 | 2 |
| Qwen2.5-7B-Instruct | 28 | 28 / 4 | 128 | 56 | 14.175 | 12 |

이 계산에는 activation·runtime 여유와 scheduler 제한이 더 필요합니다. 4090 대역폭 1 TB/s 근사에서 Qwen3-1.7B weight 하한은 3.44 ms/step, 단순 linear 모델의 ridge는 batch 약 165입니다. context 2,048의 BF16 KV 읽기는 batch 8·32·128에서 약 1.88·7.52·30.06 GB이므로 weight만 넣은 ridge가 실제 decode를 설명하지 못할 수 있습니다.

## 해석과 trade-off

- **batching의 이득:** HF 수동 batch 표는 weight를 한 번 읽는 step에서 더 많은 요청을 처리한 결과를 보여 줍니다. 긴 context의 KV는 요청별로 읽으므로 같은 이득이 항상 유지되지는 않습니다.
- **엔진 비교의 답:** 공정한 HF `generate()` ↔ SGLang 표에서 SGLang이 빨랐던 조건을 그대로 보고합니다. 후보 원인은 CUDA graph·최적화 커널·스케줄링이지만 이 실험은 셋을 분리하지 않습니다. Session 5·6에서 graph OFF와 trace로 좁힙니다.
- **동기화 batch의 한계:** 모든 요청이 같은 길이로 동시에 도착했습니다. SGLang의 continuous batching 이득을 이 숫자만으로 증명할 수 없습니다.
- **메모리 비교의 한계:** HF `peak_mem_gib`는 실행 중 allocated peak이고 SGLang 서버는 KV pool을 미리 잡습니다. 같은 열이 있다고 같은 의미로 해석하지 않습니다.

## 흔한 실수

1. HF 수동 `decode_tok_per_s`와 SGLang 요청 전체 처리량을 나란히 놓고 엔진 배율을 주장함 → HF `generate()` 비교를 사용합니다.
2. batch 전체 wall time을 `e2e`라고 부름 → `batch_makespan_s`로 쓰고 개별 TTFT·ITL·E2E와 분리합니다.
3. HF GPU prefill과 SGLang 클라이언트 TTFT의 차이를 순수 커널 차이로 해석함 → 측정 경계를 캡션에 적습니다.
4. 반복 중앙값 하나로 작은 차이를 일반화하거나 완료 token 수가 다른 행을 비교함 → 완료 조건을 검사하고 반복을 추가합니다.
5. H100 값을 RTX 4090 예상치나 검증된 예산으로 제시함 → 학생 GPU에서 같은 명령을 다시 재고 실제 시간·비용을 기록합니다.
