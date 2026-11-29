# 채팅 중 긴 문서 요청 — mixed best-practice guide

> 아래 H100 숫자는 2026-11-29 강사 리허설의 최신 `grouped` 실행입니다. raw text/hash와 divergence 수치를 포함하지만 RTX 4090 목표값이나 order-balanced paired 결과는 아닙니다. 학생은 허용 flag로 만든 자기 후보와 새 paired campaign을 제출해야 합니다.

## 1. Workload를 먼저 해석합니다

| 항목 | `standard` | `stress` |
|---|---|---|
| 채팅 | 16개, 입력 256, 출력 512 | 동일 |
| 긴 문서 | 1개, 입력 16,000, 출력 8 | 2개로 증가 |
| 문서 도착 | 모든 채팅의 첫 SSE chunk 후 25 ms | 동일 |
| 유효한 간섭 조건 | 각 문서 도착 시 채팅의 75% 이상이 streaming 중 | 동일 |

핵심은 **문서 prefill을 빨리 끝내는 것과 채팅 화면이 멈추지 않게 하는 것의 충돌**입니다. `document_ttft_ms_mean`만 최소화하면 긴 prefill이 채팅을 밀어내는 설정이 이길 수 있습니다. 반대로 채팅만 보호하면 문서 응답이 늦어집니다.

- `chat_itl_ms_p99`: chunk에 여러 token이 있을 때의 token 간격 추정치입니다. 대부분의 간격을 봅니다.
- `chat_gap_ms_max`: 실제 SSE chunk 도착 사이의 최장 공백입니다. 드문 한 번의 멈춤을 포착합니다.
- `min_chats_overlapping`: 문서가 실제 채팅 decode와 겹쳤는지 검증합니다. 12/16 미만이면 그 run의 간섭 실험은 무효입니다.

## 2. 결과를 보기 전에 가설을 고정합니다

다음은 **학생이 사전 등록 문장을 작성하는 예시이며 H100 실행 전에 기록됐다는 주장이 아닙니다.** 자기 baseline에서 방향과 허용 악화 폭을 숫자로 채우세요.

| 후보 | 기전에 대한 예측 | 반례로 확인할 지표 |
|---|---|---|
| `mixed_chunk` | prefill과 decode를 한 chunk에 섞으면 최장 채팅 공백은 줄어든다. 문서 TTFT는 나빠지지 않는 범위를 사전에 정한다. | 최장 gap은 줄지만 p99 ITL이나 문서 TTFT가 나빠질 수 있다. |
| `decode_interval` | prefill 뒤 decode 기회를 주면 채팅 공백이 줄어든다. | decode 우선 기회가 문서 prefill 완료를 늦출 수 있다. |
| 자기 후보 예: chunk 512 | 더 작은 prefill chunk가 한 번의 독점 시간을 줄인다. | chunk 수와 scheduling overhead가 늘어 문서 TTFT·throughput이 나빠질 수 있다. |

100 ms ITL/gap 한도는 예시입니다. 후보 결과를 본 뒤 원하는 설정이 통과하도록 바꾸지 말고, `milestones.md`와 분석 명령에 먼저 고정하세요.

## 3. 탐색과 확인 명령

제공 후보의 메커니즘을 탐색하는 명령입니다.

```bash
python3 final_projects/run.py mixed \
  --configs baseline,mixed_chunk,decode_interval \
  --profiles standard,stress --seeds 11 --order grouped \
  --out results/final/mixed-screen
python3 final_projects/analyze.py results/final/mixed-screen \
  --chat-itl-ms 100 --chat-gap-ms 100 \
  --csv results/final/mixed-screen/summary.csv \
  --plot results/final/mixed-screen/summary.png
```

자기 후보는 제공 이름을 그대로 제출하지 말고 custom JSON에 추가합니다. 아래 `mine`은 chunk 크기만 1,024에서 512로 바꾸는 **실험 설정 예시**이며 성능 결과를 주장하지 않습니다.

```bash
mkdir -p results/final
cp final_projects/configs.json results/final/mixed_configs.json
# mixed.configs.mine = ["--chunked-prefill-size", "512"]
python3 final_projects/run.py mixed \
  --config-file results/final/mixed_configs.json \
  --configs baseline,mine --profiles standard,stress \
  --seeds 22,33,44 --order paired --out results/final/mixed-confirm
python3 final_projects/analyze.py results/final/mixed-confirm \
  --chat-itl-ms 100 --chat-gap-ms 100 \
  --csv results/final/mixed-confirm/summary.csv \
  --plot results/final/mixed-confirm/summary.png
```

탐색 seed 11과 확인 seed 22·33·44를 분리했습니다. `--order paired`는 seed마다 서버 기동 순서를 뒤집습니다. 같은 seed의 raw timeline으로 마지막 근거를 확인합니다.

```bash
python3 final_projects/extract_log.py results/final/mixed-confirm mine standard 22 \
  > results/final/mixed-confirm/mine-standard-s22.log
python3 session04_scheduler/code/plot_timeline.py \
  results/final/mixed-confirm/raw/{baseline,mine}_standard_s22.timeline.json \
  --gap-label "SSE chunk gap (ms)" --out results/final/mixed-confirm/timeline.png
```

## 4. 실제 H100 관찰과 실패한 시도

원본은 [runs CSV](../../docs/worked-results/project/data/h100_mixed_runs.csv), [분석 CSV](../../docs/worked-results/project/data/h100_mixed_summary.csv), [manifest](../../docs/worked-results/project/data/h100_mixed_manifest.json)입니다. H100 80GB, SGLang 0.5.23, Qwen3-1.7B, seed 11·22·33, `grouped`입니다. 모든 run의 `min_chats_overlapping`은 16이었습니다.

세 seed 평균과 gap 범위는 다음과 같습니다.

| profile | config | 문서 TTFT 평균 (ms) | 채팅 p99 ITL 평균 (ms) | 최장 gap 범위 (ms) | 100 ms gap SLO | text match |
|---|---|---:|---:|---:|---|---:|
| standard | baseline | 158.641 | 3.941 | 149.695–150.730 | 세 seed 모두 실패 | 51/51 |
| standard | mixed_chunk | 161.954 | 10.582 | 12.423–13.675 | 통과 | 41/51 |
| standard | decode_interval | 193.478 | 12.279 | 14.395–14.692 | 통과 | 44/51 |
| stress | baseline | 234.233 | 4.547 | 298.326–299.891 | 세 seed 모두 실패 | 54/54 |
| stress | mixed_chunk | 257.232 | 12.601 | 14.000–14.494 | 통과 | 44/54 |
| stress | decode_interval | 289.950 | 13.632 | 14.744–14.868 | 통과 | 48/54 |

**부정적 결과를 그대로 읽습니다.**

1. **baseline은 문서 TTFT가 가장 빨랐지만 실패 후보입니다.** 낮은 p99 ITL도 최장 150 ms·300 ms 공백을 숨기지 못했습니다.
2. **mixed_chunk는 gap을 크게 줄였지만 문서 TTFT는 악화했습니다.** 후보−baseline은 standard에서 +3.313 ms, 95% CI [+1.610, +5.016], stress에서 +23.000 ms [+18.012, +27.987]입니다. "모든 지표 개선"이 아니라 SLO를 회복한 tradeoff입니다.
3. **decode_interval도 gap은 줄였지만 더 나쁜 문서 TTFT를 냈습니다.** 후보−baseline은 standard +34.837 ms [+34.441, +35.233], stress +55.717 ms [+52.147, +59.288]입니다. 이 실행에서는 mixed_chunk보다 선택 근거가 약합니다.
4. stress에서도 mixed_chunk의 gap은 14.494 ms 이하로 유지됐지만, 문서 TTFT 악화는 standard보다 커졌습니다. standard만 보고 일반화할 수 없습니다.

이 숫자들만으로 내부 kernel 원인을 단정하지 마세요. 문서 도착선 뒤 timeline의 빈 구간과 같은 run의 `Prefill batch`/`Decode batch` 순서를 연결하고, 개별 kernel 귀속이 필요하면 extend trace를 추가합니다. [수업 H100 타임라인](../../docs/worked-results/session04.md)도 p99와 최장 공백이 다르게 움직인 선행 관찰입니다.

## 5. Paired CI, stress, 판단의 경계

이 요약의 CI는 같은 seed끼리 후보−baseline을 묶은 값이지만, **서버 실행은 `grouped`였으므로 order-balanced paired 실험이 아닙니다.** 이 결과로 기동 순서 효과가 제거됐다고 말하면 안 됩니다. 최종 후보는 새 seed와 `--order paired`로 다시 측정하고 다음을 보고합니다.

- profile별 각 seed의 SLO 위반과 후보−baseline 차이, 평균 및 95% CI
- CI가 0을 걸치는지, 세 번뿐인 반복의 불확실성이 큰지
- standard에서 채택한 설정이 stress에서도 SLO와 objective를 유지하는지
- 한도를 합리적으로 엄격하게 했을 때 순위가 바뀌는지 — 단, 최종 한도는 사전 고정
- 더 빠른 문서 TTFT와 더 짧은 채팅 공백 중 무엇을 얻고 무엇을 포기하는지

이 H100 100 ms 기준만 놓고 볼 때 baseline은 제외되고 mixed_chunk가 decode_interval보다 나은 후보입니다. 그러나 이는 현재 장비의 배포 승인이 아니며, 문서 TTFT 회귀와 실행 순서 한계를 포함한 조건부 해석입니다.

## 6. Correctness와 현재 증거

이번 18개 run·315개 raw 요청은 `text`와 `output_sha256`을 모두 보존하고, 저장 hash·요청 ID·완료 수·workload hash를 검증했습니다. mixed_chunk는 standard 10/51, stress 10/54 mismatch, decode_interval은 각각 7/51·6/54 mismatch였습니다. 따라서 **SLO와 문서 TTFT의 개선/회귀는 분석할 수 있지만, output-equivalent 최적화라는 주장은 하지 않습니다.** mismatch 요청의 raw text를 읽고 원인 조사가 필요합니다.

[분석 출력](../../docs/worked-results/project/data/h100_mixed_analysis.txt) · [요약 그림](../../docs/worked-results/project/data/h100_mixed_summary.png) · [baseline raw 예시](../../docs/worked-results/project/data/h100_mixed_baseline_standard_s11_raw.json) · [mixed_chunk raw 예시](../../docs/worked-results/project/data/h100_mixed_chunk_standard_s11_raw.json)

새 실행에서도 server launch 전 허용 scheduling/KV/CUDA-graph flag만 사용하고 quantization·dtype·model/host/port takeover를 거부해야 합니다. 입력 hash·완료 수·요청 ID·저장 output hash 무결성은 필수이며, run별 `output_mismatch_count`, `output_comparisons`, `output_match_percent`와 summary 합산을 발표 표에 포함합니다. text mismatch 자체는 성능 분석을 중단하지 않지만, exact equality나 품질 동등성을 주장할 근거도 아닙니다. `pass`는 SLO 판정입니다.

## 7. 발표 checklist

- [ ] 채팅과 문서의 수·길이·도착 시점, standard→stress 변화를 설명했다.
- [ ] 결과를 보기 전에 정한 가설·수치 예측·ITL/gap 한도를 보여 줬다.
- [ ] 제공 예시와 다른 자기 후보와 변경 flag 하나를 명시했다.
- [ ] baseline의 SLO 실패와 채택하지 않은 후보의 나쁜 지표를 숨기지 않았다.
- [ ] seed별 값, 후보−baseline 평균·CI, standard/stress를 함께 제시했다.
- [ ] overlap이 유효한 run의 timeline과 서버 로그를 같은 seed로 연결했다.
- [ ] 현재 campaign의 raw hash 검증과 run·summary divergence 수치를 제시했다.
- [ ] H100/RTX 4090, grouped/paired, 과거/현재 결과를 구분했다.
- [ ] 문서 TTFT–채팅 공백 tradeoff와 남은 원인 규명 실험으로 결론했다.
