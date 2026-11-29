# 마감이 있는 배치 생성 — batch best-practice guide

> 아래 H100 숫자는 2026-11-29 강사 리허설의 최신 `grouped` 실행입니다. raw text/hash와 divergence 수치를 포함하지만 RTX 4090 목표값이나 order-balanced paired 결과는 아닙니다. 학생은 자기 running-limit 후보와 새 paired campaign을 제출해야 합니다.

## 1. Workload와 통제 변수를 먼저 해석합니다

| 항목 | `standard` | `stress` |
|---|---|---|
| 하나의 배치 작업 | 96개 요청을 동시에 제출 | 동일 |
| 입력 / 출력 | 512 / 128 tokens | 입력 동일, 24개 요청만 출력 384 |
| client worker | 32 | 32 |
| decode CUDA graph 상한 | 32 | 32 |
| 바꾸는 서버 값 | `max-running-requests` 8·16·32 또는 자기 값 | standard와 동일 |

96개가 모두 도착한 시점부터 마지막 요청이 끝날 때까지가 사용자 관점의 배치 지연입니다. 따라서 다음을 구분합니다.

- `wall_s`: 전체 배치 makespan. 사전 deadline을 적용하는 주 SLO입니다.
- `output_tok_per_s`: 완료한 output token을 전체 작업 시간으로 나눈 objective입니다.
- `job_finish_s_p95`: 제출 origin부터 각 요청 완료까지이며 client queue를 포함합니다.
- `http_e2e_ms_p95`: worker가 실제 HTTP 요청을 본낸 뒤의 요청별 시간입니다. client queue를 제외하므로 **전체 배치 deadline 대용이 아닙니다.**

running limit을 바꿀 때 client worker·입출력 길이·graph 상한·모델을 함께 바꾸면 원인을 분리할 수 없습니다.

## 2. 결과를 보기 전에 가설을 고정합니다

다음은 **학생 사전 등록 문장의 예시이며 H100 실행 전에 기록됐다는 주장이 아닙니다.** 자기 baseline 측정 전에 방향과 허용 회귀 폭을 숫자로 채우세요.

| 후보 | 기전에 대한 예측 | 반례로 확인할 지표 |
|---|---|---|
| cap 8→16 | 실제 decode batch가 커져 throughput이 늘고 makespan이 줄어든다. | KV 부족·retract·queue 이동으로 늦은 요청이 생길 수 있다. |
| cap 16→32 | client worker 32까지 서버가 더 많이 실행해 추가 이득이 있다. | GPU 포화로 이득이 작아지거나 p95 완료·OOM·graph miss가 나빠질 수 있다. |
| 자기 후보 예: cap 24 | 16과 32 사이에서 throughput 이득과 늦은 요청의 균형이 좋아진다. | cap32보다 낮은 ceiling이 makespan을 늘리거나, 16과 차이가 CI보다 작을 수 있다. |

12초 deadline은 예시입니다. 결과를 본 뒤 후보가 통과하도록 조정하지 말고 `milestones.md`, `run.sh`, 분석 명령에 같은 값을 고정하세요.

## 3. 탐색과 확인 명령

```bash
python3 final_projects/run.py batch \
  --configs baseline,cap16,cap32 \
  --profiles standard,stress --seeds 11 --order grouped \
  --out results/final/batch-screen
python3 final_projects/analyze.py results/final/batch-screen \
  --deadline-s 12 \
  --csv results/final/batch-screen/summary.csv \
  --plot results/final/batch-screen/summary.png
```

자기 후보는 custom JSON에서 하나의 통제 변수로 분리합니다. 아래 `mine`은 running limit만 24로 둔 **설정 예시**이며 측정된 우위를 주장하지 않습니다.

```bash
mkdir -p results/final
cp final_projects/configs.json results/final/batch_configs.json
# batch.configs.mine = ["--max-running-requests", "24"]
python3 final_projects/run.py batch \
  --config-file results/final/batch_configs.json \
  --configs baseline,mine --profiles standard,stress \
  --seeds 22,33,44 --order paired --out results/final/batch-confirm
python3 final_projects/analyze.py results/final/batch-confirm \
  --deadline-s 12 \
  --csv results/final/batch-confirm/summary.csv \
  --plot results/final/batch-confirm/summary.png
python3 final_projects/extract_log.py results/final/batch-confirm mine stress 22 \
  > results/final/batch-confirm/mine-stress-s22.log
python3 common/logparse.py results/final/batch-confirm/mine-stress-s22.log
```

탐색 seed 11과 확인 seed 22·33·44를 분리하고, `--order paired`로 서버 기동 순서를 번갈아 바꿉니다. 완료 수가 96이 아니거나 workload hash가 다른 run은 성능 비교에 쓰지 않습니다.

## 4. 실제 H100 관찰과 채택하지 않은 시도

원본은 [runs CSV](../../docs/worked-results/project/data/h100_batch_runs.csv), [분석 CSV](../../docs/worked-results/project/data/h100_batch_summary.csv), [manifest](../../docs/worked-results/project/data/h100_batch_manifest.json)입니다. H100 80GB, SGLang 0.5.23, Qwen3-1.7B, seed 11·22·33, `grouped`입니다. 모든 run에서 96/96 요청이 완료했습니다.

| profile | config | output tok/s 평균 | `wall_s` 평균 (범위) | job finish p95 평균 (s) | HTTP E2E p95 평균 (ms) |
|---|---|---:|---:|---:|---:|
| standard | cap8 baseline | 2,948.779 | 4.167 (4.166–4.168) | 4.165 | 1,387.665 |
| standard | cap16 | 5,150.378 | 2.386 (2.385–2.387) | 2.384 | 794.344 |
| standard | cap32 | 7,943.488 | 1.547 (1.543–1.553) | 1.545 | 521.172 |
| stress | cap8 baseline | 2,682.093 | 6.872 (6.860–6.894) | 6.031 | 2,795.558 |
| stress | cap16 | 4,651.256 | 3.967 (3.877–4.145) | 3.583 | 1,961.693 |
| stress | cap32 | 6,938.231 | 2.657 (2.654–2.660) | 2.403 | 1,447.881 |

후보−baseline throughput 차이도 같은 방향입니다.

| profile | config | 평균 차이 (tok/s) | 95% CI (tok/s) | 12초 deadline |
|---|---|---:|---:|---|
| standard | cap16 | +2,201.599 | [+2,192.427, +2,210.771] | 모든 seed 통과 |
| standard | cap32 | +4,994.708 | [+4,919.445, +5,069.972] | 모든 seed 통과 |
| stress | cap16 | +1,969.163 | [+1,517.577, +2,420.750] | 모든 seed 통과 |
| stress | cap32 | +4,256.138 | [+4,251.879, +4,260.398] | 모든 seed 통과 |

**부정적 결과와 잘못된 해석도 남깁니다.**

1. cap8 baseline은 deadline을 통과했지만 두 profile에서 throughput·makespan 모두 열등했습니다. “SLO pass”만으로 최적 설정이라고 부를 수 없습니다.
2. cap16도 개선했지만 이 workload에서는 cap32가 cap16보다 더 빨랐으므로 최종 후보로 채택하지 않았습니다. 이것은 실패한 실험을 삭제하라는 뜻이 아니라 비교표에 남겨야 할 중간 결과입니다.
3. HTTP E2E p95를 deadline에 대입하는 분석은 기각합니다. 예를 들어 client queue를 제외한 값이 작아도 마지막 요청까지의 `wall_s`가 따로 존재합니다.
4. 이 아카이브에는 서버 시작 실패·OOM·retract가 성능을 망가뜨린 run이 없습니다. 그런 실패를 꾸며내지 마세요. 자기 실험에서 발생하면 새 결과 경로, 로그, 실패 시점의 `#running-req`·`#queue-req`·KV 사용량과 재시도 여부를 기록합니다.

cap32의 우위가 이 실험 범위를 넘는 일반 법칙은 아닙니다. 실제 로그에서 running request 수와 CUDA graph 적용 여부를 확인하고, 32보다 큰 client concurrency나 더 큰 KV pressure로 extrapolate하지 마세요. [수업 H100 graph 상한 예시](../../docs/worked-results/session05.md#재현)에서는 실제 `#running-req` 16에서 graph가 적용됐고 64에서는 적용되지 않았습니다. [수업 CSV](data/batch_graph_reference.csv)의 client-concurrency 비교와 본 프로젝트의 server-cap 비교도 혼동하면 안 됩니다.

## 5. Paired CI, stress, tradeoff

이 요약은 같은 seed의 후보−baseline 차이로 CI를 계산했지만 **실행 순서는 `grouped`였습니다.** order-balanced paired 결과라고 부르지 마세요. 최종 자기 후보는 새 seed와 `--order paired`로 다음을 확인합니다.

- profile별 모든 seed의 `wall_s <= deadline`과 96/96 완료
- throughput 후보−baseline의 seed별 값, 평균, 95% CI와 방향 일관성
- `job_finish_s_p95`와 마지막 몇 개 `finish_s`: 평균 throughput이 좋아도 tail이 밀리는지
- `t_start_rel`이 큰 요청의 client queue와 서버 로그의 `#queue-req`를 구분했는지
- stress의 긴 24개 요청에서도 standard의 선택이 유지되는지
- 더 큰 cap이 KV pressure·retract·graph miss·OOM을 유발하지 않았는지

이 H100 workload에서는 cap32가 deadline을 지키면서 가장 높은 throughput과 가장 짧은 makespan을 보였고 stress에서도 같은 순위였습니다. 다만 cap16 대비 추가 이득, 세 번의 반복, grouped 기동 순서, 현재 GPU와 다른 절대 성능을 함께 보고해야 합니다. 측정되지 않은 대규모 배치 안정성이나 메모리 안전성을 추천 문구에 넣지 마세요.

## 6. Correctness와 현재 증거

이번 18개 run·1,728개 raw 요청은 `text`와 `output_sha256`을 모두 보존하고 저장 hash·요청 ID·완료 수·workload hash를 검증했습니다. cap16은 standard 79/288, stress 81/288 mismatch, cap32는 각각 82/288·84/288 mismatch였습니다. 즉 deadline과 throughput은 개선됐지만 **이 run들의 text가 baseline과 같다고 주장할 수는 없습니다.** output-equivalent 성능 향상이 아니라 divergence를 포함한 조건부 결과로 발표해야 합니다.

[분석 출력](../../docs/worked-results/project/data/h100_batch_analysis.txt) · [요약 그림](../../docs/worked-results/project/data/h100_batch_summary.png) · [baseline raw 예시](../../docs/worked-results/project/data/h100_batch_baseline_standard_s11_raw.json) · [cap32 raw 예시](../../docs/worked-results/project/data/h100_batch_cap32_standard_s11_raw.json)

새 실행에서도 허용 scheduling/KV/CUDA-graph flag만 server launch 전에 통과시키고 quantization·dtype·model/host/port takeover를 거부합니다. 입력 hash·완료 수·요청 ID·저장 output hash 무결성을 검증하고, run별 `output_mismatch_count`, `output_comparisons`, `output_match_percent`와 summary 합산을 필수로 보고합니다. scheduling arm의 text mismatch는 numerical-divergence 증거로 조사하며 성능 분석 자체는 계속합니다. `pass`는 deadline만 통과했다는 뜻이지 exact output equality나 품질 동등성을 뜻하지 않습니다.

## 7. 발표 checklist

- [ ] 96개 요청·client worker 32·출력 길이와 stress의 24개 긴 요청을 설명했다.
- [ ] running limit 외 통제 변수와 사전 가설·수치 예측·deadline을 제시했다.
- [ ] 제공 cap16/32와 다른 자기 후보와 설정 파일을 보여 줬다.
- [ ] cap8/cap16을 포함한 모든 시도와 실패 로그가 있으면 그대로 남겼다.
- [ ] `wall_s`에 deadline을 적용하고 HTTP E2E와 혼동하지 않았다.
- [ ] throughput 차이·CI·makespan·tail·stress를 함께 설명했다.
- [ ] client queue와 server queue를 raw `t_start_rel` 및 `#queue-req`로 구분했다.
- [ ] 현재 campaign의 raw hash 검증과 run·summary divergence 수치를 제시했다.
- [ ] H100/RTX 4090, grouped/paired, 과거/현재 결과를 구분했다.
- [ ] 측정 범위를 넘는 cap 일반화 없이 tradeoff와 다음 실험으로 끝냈다.
