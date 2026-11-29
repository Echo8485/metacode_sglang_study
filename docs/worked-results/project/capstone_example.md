# Capstone 작성 예시 — 실패한 최적화도 근거로 남기기

> **자료 성격:** 2026-11-29 강사 H100 80GB 리허설의 실제 CSV만 사용합니다. RTX 4090에서 기대할 수치나 학생의 최종 결과가 아닙니다. 제공 설정 `lpm`·`lfu`를 분석한 예시이므로, 학생이 자기 후보를 추가해야 한다는 요구사항을 대체하지 않습니다.

## 1. Workload를 먼저 분석합니다

`prefix` 트래픽은 요청 96개, client 동시성 32, 입력 2,048 token, 출력 64 token입니다. 입력 중 1,536 token을 공유하지만 `standard`는 prefix 8그룹, `stress`는 24그룹입니다. KV pool은 24,576 token으로 제한했습니다. 따라서 확인할 질문은 "요청 순서나 eviction 정책이 재사용을 늘려도 p95 TTFT가 실제로 짧아지는가"이며, cache hit만으로 성공을 선언할 수 없습니다.

독립 가설은 결과를 보기 전에 다음처럼 고정해야 합니다. **"FCFS+LRU에서 LPM+LRU로 바꾸면 같은 그룹의 요청이 가까이 배치되어 uncached input이 줄고, p95 TTFT도 감소할 것이다."** 이는 위 실제 실행의 메커니즘을 설명하기 위한 작성 예시이며, 학생은 자기 후보와 수치 예측을 별도로 등록해야 합니다.

## 2. 시도와 실패를 숨기지 않습니다

첫 탐색 실행은 seed 11·22·33, `grouped` 순서였습니다([실행 manifest](data/h100_prefix_screen_manifest.json)). [실제 탐색 CSV](data/h100_prefix_screen_runs.csv)에서 다음을 확인할 수 있습니다.

| 시도 | 실제 관찰 | 판단과 다음 행동 |
|---|---|---|
| `lfu`: FCFS에서 eviction만 LRU→LFU | `standard` p95 TTFT의 seed별 후보−baseline 차이는 −8.05, +4.44, +1.23 ms로 방향이 갈렸고 `stress`에서는 −6.00, −0.69, −3.02 ms였습니다. 평균 cache hit도 거의 같았습니다. | 작은 탐색 효과를 성공으로 부르지 않고 최종 후보에서 제외합니다. 서버 시작 순서가 고정된 `grouped` 실행이라는 한계도 남깁니다. |
| `lpm`: scheduling만 FCFS→LPM | `standard` p95 TTFT 차이는 +11.75, +21.26, +18.45 ms로 세 seed 모두 나빴습니다. | cache 재사용 가설과 TTFT 가설을 분리하고, paired 확인에서도 같은 실패가 재현되는지 조사합니다. |

탐색과 확인에서 seed 22·33이 겹치므로 이 자료는 완전히 분리된 holdout 확인이 아닙니다. 학생 본 실험은 탐색에 쓰지 않은 seed를 사용해야 합니다. 이 겹침을 숨기고 "독립 확인"이라고 쓰면 안 됩니다.

## 3. 실패한 후보의 paired 결과도 보고합니다

seed 22·33·44에서 설정 순서를 바꾼 [실제 paired CSV](data/h100_prefix_paired_runs.csv)와 [분석 CSV](data/h100_prefix_paired_summary.csv)의 값입니다.

| profile | 설정 | p95 TTFT 평균 (ms) | 후보−baseline (ms) | 95% CI (ms) | 평균 cache hit | 평균 uncached input | 평균 output tok/s |
|---|---|---:|---:|---:|---:|---:|---:|
| standard | baseline | 387.37 | 0 | — | 66.41% | 66,048 | 3,806.98 |
| standard | lpm | 410.56 | +23.19 | [+14.68, +31.70] | 67.97% | 62,976 | 3,849.75 |
| stress | baseline | 810.15 | 0 | — | 0.00% | 196,608 | 2,014.61 |
| stress | lpm | 976.76 | +166.61 | [+126.43, +206.78] | 33.42% | 130,901 | 2,454.07 |

**근거와 판단.** `summary.csv`에서 prefix의 `pass`는 추가 SLO 한도 위반이 없다는 뜻이지 baseline보다 개선했다는 verdict가 아닙니다. LPM은 uncached input을 줄였고 처리량은 높였지만, 이 프로젝트의 목표인 p95 TTFT는 두 profile의 모든 seed에서 나빴습니다. 따라서 "더 빠른 설정"이 아니라 **cache 재사용과 throughput은 좋아졌지만 TTFT 목표에 실패한 설정**으로 기록하고 baseline 유지를 권합니다. seed 22의 `standard` 행처럼 CSV 위치와 [manifest](data/h100_prefix_paired_manifest.json)의 서버 인자를 함께 인용하면, 바꾼 것이 scheduling policy뿐인지 확인할 수 있습니다.

이 숫자만으로 TTFT가 나빠진 내부 원인을 확정할 수는 없습니다. 다음 조사는 늦어진 요청의 `group`, `#queue-req`, `#new-token`을 같은 run 로그에서 연결하는 것입니다. 로그를 확인하기 전에 특정 스케줄러 경로를 원인으로 단정하지 않습니다.

## 4. Correctness와 한계를 명시합니다

앞의 paired performance 표는 초기 아카이브이지만, 아래 custom paired rehearsal와 최신 탐색은 현재 raw 계약을 충족합니다. 최신 탐색 18개 run·1,728개 raw 요청은 `text`와 `output_sha256`을 보존하고, 입력·요청 ID·저장 hash 무결성을 검증했습니다. LPM은 standard 15/288, stress 7/288 mismatch였고 LFU는 standard 10/288, stress 0/288이었습니다. 따라서 TTFT·cache·throughput 분석과 함께 run별 `output_mismatch_count`, `output_comparisons`, `output_match_percent`를 보고해야 하며 output-equivalent 개선이라고 단정하면 안 됩니다. [분석 출력](data/h100_prefix_analysis.txt) · [요약 그림](data/h100_prefix_summary.png) · [baseline raw](data/h100_prefix_baseline_standard_s11_raw.json) · [LPM raw](data/h100_prefix_lpm_standard_s11_raw.json)

최신 H100 full `prefix standard` seed 11 조사에서는 baseline–LPM text가 7/96 달랐고, 같은 config baseline-only repeat도 idx 31·34·85의 3/96이 달랐습니다. 따라서 현 runner는 quantization 같은 품질 변경 flag를 server launch 전에 거부하되, 허용된 scheduling arm 사이의 text mismatch로 성능 분석을 중단하지 않고 수치를 보고합니다. `pass`는 SLO 판정일 뿐 exact output equality를 뜻하지 않습니다.

이 예시의 한계는 H100 장비, 탐색·확인 seed 중첩, grouped 탐색의 순서 효과입니다. 학생 보고서에는 자기 RTX 4090 결과, 자기 후보, 실패한 시도, 원시 CSV/로그, run별 및 summary divergence 수치를 각각 남겨야 합니다. 실패를 삭제하고 제공 설정 중 가장 좋아 보이는 것을 고르는 방식은 프로젝트 요구사항을 충족하지 않습니다.

## 5. Custom candidate의 exact submission rehearsal

commit `5864ce9`를 bundle로 clone한 뒤 [custom config](data/h100_prefix_custom_config.json)의 `mine`을 `submission_run.sh`에 그대로 넣었습니다. `mine`은 LPM scheduling과 명시적 decode graph list `[1,2,4,8,16,32]`를 함께 바꾸므로, 아래 차이를 LPM 하나의 인과 효과로 해석하지 않습니다. 서버 시작 로그에서도 같은 graph list가 capture된 것을 확인했습니다.

| profile | baseline TTFT 평균 (ms) | mine TTFT 평균 (ms) | mine−baseline 및 95% CI (ms) | mine mismatch / comparisons |
|---|---:|---:|---|---:|
| standard | 390.624 | 407.869 | +17.245 [−3.010, +37.500] | 44/288 |
| stress | 814.532 | 897.404 | +82.872 [−241.672, +407.417] | 7/288 |

12개 run·1,152개 요청이 모두 완료했고 seed 22·33·44, standard+stress, `--order paired`, raw text/hash, workload hash와 요청 ID를 검증했습니다. 두 CI 모두 0을 포함하므로 개선을 주장하지 않습니다. `pass`도 TTFT 추가 한도가 없다는 뜻이지 성능 우위나 출력 일치를 뜻하지 않습니다. [manifest](data/h100_prefix_custom_manifest.json) · [runs](data/h100_prefix_custom_runs.csv) · [summary](data/h100_prefix_custom_summary.csv) · [분석](data/h100_prefix_custom_analysis.txt) · [그림](data/h100_prefix_custom_summary.png) · [baseline raw](data/h100_prefix_custom_baseline_standard_s22_raw.json) · [mine raw](data/h100_prefix_custom_mine_standard_s22_raw.json)

재현은 저장소 루트에서 다음처럼 실행합니다. 결과 경로가 이미 있으면 새 이름을 씁니다.

```bash
bash final_projects/submission_run.sh \
  results/final/custom-confirm \
  docs/worked-results/project/data/h100_prefix_custom_config.json
```
