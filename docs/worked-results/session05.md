# Session 5 worked example — step 시간과 최적화 조건

> **H100 참고 결과입니다. 학생 제출용 RTX 4090 결과가 아닙니다.**

## 0. 환경과 검증 경계

- NVIDIA H100 80GB HBM3 1장(`CUDA_VISIBLE_DEVICES=0`), SGLang 0.5.23, torch 2.14.1+cu130, Qwen3-1.7B BF16입니다.
- 서버가 필요한 비교는 모두 같은 H100에서 했습니다. `one_batch`와 HTTP 부하의 시간은 서로 다른 측정 경로이므로 한 열에 섞지 않았습니다.
- 학생 기준 장비는 RTX 4090 24GB와 총 $20 예산입니다. 4090의 latency, throughput, 자동 KV pool 크기, backend 선택, FP8 성능과 소요 시간·비용은 별도 rehearsal이 필요합니다. 아래 값을 4090 예측치로 제출하면 안 됩니다.
- Perfetto 파일과 숫자 요약은 확인했지만 UI 화면 자체는 시각 검수하지 않았습니다.

## 1. CUDA graph: 질문·가설·workload

**질문.** decode graph를 켜면 step마다 여러 CUDA 커널을 다시 요청하는 비용이 얼마나 줄고, batch/context가 커질 때 효과가 어떻게 달라지는가?

**사전 예측.** batch 1에서는 launch overhead 비중이 커서 ON/OFF 차이가 클 것으로 예상했습니다. batch가 커지거나 입력이 512→2,048로 길어지면 GEMM/KV 읽기 시간이 길어져 상대 배율은 작아질 것으로 예상했습니다. 단, 각 조건의 절대 감소량이 같은지는 예측하지 않았습니다.

**고정 workload.** 입력 512에서는 출력 64, batch 1·16·64·128, 입력 2,048에서는 출력 64, batch 1·16입니다. 각 실행에서 warm-up 뒤 decode step의 **중앙값 한 개**를 사용했습니다. 실행 자체는 조건당 한 번이므로 실행 간 CI는 없습니다. `input_len/output_len/batch_size`가 다른 행을 짝짓지 않았습니다.

### 정확한 재현 명령

```bash
BS="1 16 64 128" IN=512 OUT=64 bash session05_execution/code/onebatch_sweep.sh base
BS="1 16 64 128" IN=512 OUT=64 bash session05_execution/code/onebatch_sweep.sh nograph --cuda-graph-backend-decode disabled
BS="1 16" IN=2048 OUT=64 bash session05_execution/code/onebatch_sweep.sh base_2k
BS="1 16" IN=2048 OUT=64 bash session05_execution/code/onebatch_sweep.sh nograph_2k --cuda-graph-backend-decode disabled

# H100 원본은 peak 3350 GB/s. 학생 4090이면 1008로 바꿉니다.
python3 session05_execution/code/onebatch_to_csv.py docs/worked-results/data/s05_onebatch.jsonl \
  --peak-gbs 3350 --out docs/worked-results/data/s05_onebatch.csv
python3 session05_execution/code/compare_arms.py docs/worked-results/data/s05_onebatch.csv \
  --on base,base_2k --off nograph,nograph_2k \
  --keys input_len,output_len,batch_size --metric median_decode_latency_ms \
  --out results/s05_graph_effect.csv
python3 common/plot.py results/s05_graph_effect.csv --x batch_size \
  --y effect_off_over_on --group input_len --logx --out figures/s05_graph_effect.png
```

### H100 결과

| 입력 | batch | ON (ms) | OFF (ms) | OFF / ON | KV 읽기 추정 비중 |
|---:|---:|---:|---:|---:|---:|
| 512 | 1 | 2.499 | 10.616 | 4.25× | 1.8% |
| 512 | 16 | 3.008 | 11.305 | 3.76× | 22.5% |
| 512 | 64 | 4.386 | 11.305 | 2.58× | 53.7% |
| 512 | 128 | 6.006 | 11.428 | 1.90× | 69.9% |
| 2,048 | 1 | 2.585 | 11.232 | 4.35× | 6.5% |
| 2,048 | 16 | 3.914 | 11.969 | 3.06× | 52.6% |

[요약 CSV](data/s05_onebatch.csv) · [one_batch 원본 JSONL](data/s05_onebatch.jsonl) · [도구로 생성한 ON/OFF 짝](data/s05_graph_effect.csv)

**해석.** batch 16에서 입력을 늘리자 배율이 3.76→3.06배로 줄었습니다. 다만 batch 1은 4.25→4.35배로 줄지 않았으므로 “긴 context에서는 언제나 배율이 감소”라고 일반화할 수 없습니다. batch 16의 절대 감소량은 8.30→8.06 ms로 비슷했습니다. `kv_share_pct`는 context와 배치로 추정한 bytes 비율이고, `bw_util_pct`도 실측 DRAM 카운터가 아니라 모델 기반 proxy입니다.

**동작 확인.** 시작 로그의 `Capture target decode CUDA graph end. bs=`에서 이 `one_batch` 실행이 batch 128까지 capture한 것을 확인했습니다. HTTP 서버에서는 `bash common/launch.sh graph_limit --cuda-graph-max-bs-decode 48`로 상한 48을 지정하고, `common/loadgen.py --num 128 --input-len 256 --output-len 256 --concurrency 16,64 --flush --tag graph_limit`를 실행했습니다. capture 목록은 48까지였고 실제 요청 16개에서는 `cuda graph: True`, 64개에서는 `False`였습니다. 동시성과 실제 decode batch를 구분해야 합니다. [서빙 로그 발췌](data/s05_http_graph_limit.txt)

## 2. FP8: 올바른 Qwen3 계산과 실제 tradeoff

### bytes와 roofline 계산

Qwen3-1.7B는 embedding/LM head가 tied이고 pinned 구현에서 해당 tensor는 BF16으로 남습니다. 따라서 전체 weight를 단순히 절반으로 나누면 안 됩니다.

```text
tied embedding BF16 = 151,936 × 2,048 × 2 B = 0.622329856 GB
FP8 weight ≈ (3.44 − 0.622329856) / 2 + 0.622329856
           = 2.031164928 GB
4090 weight-only roofline = 2.031164928 / 1008 × 1000 = 2.015 ms
BF16 대비 weight-only 하한 비율 = 3.413 / 2.015 ≈ 1.694×
```

이것은 KV·sampling·launch를 뺀 weight-only 하한이며 실측 ITL 배율이 아닙니다. run별 roofline은 다음처럼 명시합니다. `fp8w`에는 기본 BF16 KV가, `fp8kv`에는 기본 BF16 weight가 적용됩니다.

```bash
python3 session05_execution/code/onebatch_to_csv.py results/s05_onebatch.jsonl \
  --weight-gb-by-run fp8w=2.031164928 --kv-bytes-by-run fp8kv=57344
```

FP8 저장/시작 가능과 native FP8 acceleration은 구분합니다. 시작되지 않으면 해당 GPU·backend·버전 조합의 로그를 기록하고, 시작됐어도 오래된 GPU에서는 native 가속 없이 느려질 수 있습니다.

### H100 메모리와 속도

| 설정 | 로그 weight mem | KV #tokens | ITL p50 @c=1 (ms) | output tok/s @c=16 | output tok/s @c=64 |
|---|---:|---:|---:|---:|---:|
| BF16 | 3.28 GB | 579,196 | 2.2666 | 5,304.5 | 12,573.7 |
| FP8 weight | 1.92 GB | 591,941 | 2.0073 | 5,889.0 | 13,685.2 |
| FP8 KV | 3.28 GB | 1,158,393 | 2.3763 | 5,242.2 | 13,318.0 |

[양자화 CSV](data/s05_quant.csv) · [메모리 로그 발췌](data/s05_quant_memory.txt)

- FP8 weight의 c=1 ITL은 이 실행에서 1.129배였습니다. weight-only roofline 1.694배와는 다릅니다. 나머지 step 작업과 실제 커널 경로를 함께 봐야 합니다. weight 로딩 로그 시간도 0.67→5.80 s로 늘었습니다.
- FP8 KV는 용량이 두 배가 됐지만 c=1 ITL은 2.2666→2.3763 ms로 **4.84% 느려졌습니다.** c=16 처리량도 BF16보다 약간 낮았고 c=64에서는 높았습니다. “FP8 KV = 항상 빠름”이 아니라 용량/속도를 분리해야 하는 부정 결과입니다.
- 로그의 process mem usage와 이론 weight bytes는 정의가 다르므로 1.92 GB를 2.031 GB와 같다고 간주하지 않습니다. dtype·용량·성능을 각각 기록했습니다. 이 리허설에는 양자화 정확도 평가가 없으므로 품질 손실이 없다고 주장하지 않습니다.

## 3. NGRAM: output divergence와 성능을 함께 읽기

### 현재 스크립트의 측정 규칙

```bash
bash common/launch.sh spec_off --mem-fraction-static 0.7 --cuda-graph-max-bs-decode 8
python3 session05_execution/code/spec_ngram.py --tag off --out results/s05_spec.csv
bash common/stop.sh
bash common/launch.sh spec_ngram --speculative-algorithm NGRAM --speculative-num-draft-tokens 16 \
  --speculative-ngram-max-bfs-breadth 10 --mem-fraction-static 0.7 --cuda-graph-max-bs-decode 8
python3 session05_execution/code/spec_ngram.py --tag ngram --out results/s05_spec.csv
grep "accept len" logs/server_spec_ngram.log | tail -5
bash common/stop.sh
```

greedy·`ignore_eos=True`·동일 `max_new_tokens`를 강제하고 미완료 요청과 입력/작업량 불일치를 거부합니다. `results/s05_spec_outputs.jsonl`에는 요청별 raw text, prompt/output SHA-256, 첫 청크 token 수를 저장합니다. OFF/ON text 차이는 `output_mismatch_count`, `output_comparisons`, `output_match_percent`로 보고하며 성능 행도 남깁니다. 첫 arm은 비교 상대가 없어 comparisons=0이고 match %는 비어 있으며, 다음 arm의 짝이 불완전하면 중단합니다. post-TTFT 분자는 `completion_tokens - first_chunk_tokens`입니다.

### 현재 코드로 재측정한 H100 결과

| workload | 동시성 | OFF post-TTFT tok/s | NGRAM post-TTFT tok/s | NGRAM/OFF | text match |
|---|---:|---:|---:|---:|---:|
| repetitive | 1 | 443.3 | 3,587.7 | 8.09× | 4/4 |
| repetitive | 8 | 394.7 | 2,639.6 | 6.69× | 16/16 |
| creative | 1 | 448.8 | 423.1 | 0.943× | 0/4 |
| creative | 8 | 416.4 | 437.9 | 1.052× | 0/16 |

[현재 측정 CSV](data/s05_spec_verified.csv) · [요청별 raw text/hash](data/s05_spec_verified_outputs.jsonl) · [서버 accept-log 발췌](data/s05_spec_verified_accept.txt)

반복 코드에서는 큰 이득과 완전한 text 일치를 함께 관찰했습니다. 창작에서는 c=1이 5.7% 느렸고 c=8은 5.2% 빨랐지만, **20개 출력이 모두 달랐으므로 이 속도 차이를 output-equivalent 개선으로 해석하면 안 됩니다.** c=8의 부호도 초기 아카이브 실행과 달랐으므로 반복·CI 없이 일반화하지 않습니다. accept-log의 마지막 다섯 줄은 요청이 빠지는 drain 구간이 섞이므로 workload별 평균 accept length로 사용하지 않았습니다.

### 출력이 갈라지는 위치를 확인한 독립 probe

같은 dragon prompt를 non-stream으로 400 token 생성했을 때 두 번의 OFF는 output token ID 400개가 모두 같았지만 NGRAM은 token index 40에서 처음 달라졌습니다. OFF는 `Zephyr`, NGRAM은 `Zirak`으로 이름이 갈렸습니다. 이것은 stream text 조립만의 문제가 아니라 실제 output ID 차이입니다. 다만 이 관찰만으로 원인을 커널 수치 오차나 acceptance 구현 오류 중 하나로 단정하지 않습니다. 학생은 raw text와 output ID, 로그를 남기고 divergence를 조사해야 합니다.

[OFF probe 1](data/s05_ngram_probe_off_a.json) · [OFF probe 2](data/s05_ngram_probe_off_b.json) · [NGRAM probe](data/s05_ngram_probe_ngram.json)

별도 128-token 코드 복사 probe에서는 OFF/NGRAM hash가 같았고 NGRAM chunk token 수가 `[1,16,14,16,16,16,16,16,16,1]`였습니다. 양쪽 첫 청크가 1 token이므로 first-chunk inflation은 재현되지 않았습니다. 이것은 특정 prompt에서만 일치한 사례이며 전체 workload의 증명이 아닙니다. [축약한 correctness 증거](data/s05_spec_correctness.json)

## 4. Attention backend와 다른 과제 축

입력 512·출력 64에서 H100 자동 선택과 Triton을 한 번씩 비교했을 때 batch 16의 prefill은 42.97→644.44 ms, decode 중앙값은 3.008→2.971 ms였습니다. prefill은 첫 실행·컴파일 영향을 배제하지 못했고 0.04 ms decode 차이도 한 번의 순위이므로 결론을 내리지 않습니다. 실제 backend 로그를 남기고 warm 상태에서 반복해야 하며 이 값을 4090 flashinfer 대 Triton 결과로 쓸 수 없습니다. [backend CSV](data/s05_triton.csv)

| 바꿀 조건 | 공정한 비교와 추가 근거 |
|---|---|
| graph / overlap의 모델 크기 | 모델별 ON/OFF를 따로 묶고 capture/compile 시작 비용과 warm step을 분리합니다. |
| FP8 weight batch / FP8 KV context | run별 weight/KV bytes를 지정하고 capacity·속도·출력 품질을 따로 봅니다. |
| Attention backend context | 양쪽 backend를 명시하고 같은 GPU에서 warm prefill/decode를 반복합니다. |
| NGRAM 동시성 / draft 크기 | 같은 prompt·출력 수·hash gate에서 `accept len`과 post-TTFT 처리량을 봅니다. |
| `torch.compile` batch | 시작·첫 요청·warm step을 분리하고 compile 비용 회수 여부를 기록합니다. |

위 조건의 전체 조합을 측정한 데이터는 없습니다. 제출 노트에는 가설·정확한 명령·workload·결과·부정 결과·correctness·하드웨어 한계를 함께 적습니다.
