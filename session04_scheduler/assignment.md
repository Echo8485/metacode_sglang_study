# Session 4 과제 — Long-Prompt Interference 리포트

> 마감: Session 5 시작 24시간 전 PR · GPU 예산 **$1.2 이내**
> 제출: `submissions/session04/<github-id>/`

## 시나리오

여러분의 서비스에 "긴 문서 요약" 기능이 추가됩니다. 사용자 일부가 8K–16K token 문서를 붙여 넣습니다.
기존 채팅 사용자 한 명이라도 긴 공백을 겪으면 안 된다고 가정해, **피해자별 최악 간격의 최댓값(`victim_worst_gap_ms_max`) ≤ 100 ms**를 1차 SLO로 둡니다. 이를 통과한 설정 중 문서 요약 사용자의 TTFT가 가장 짧은 설정을 고르세요. pooled `victim_itl_ms_p99`는 보조 지표로 기록하지만 합격 기준으로 쓰지 않습니다.

여기서 간격은 클라이언트가 받은 SSE 스트림에서 계산한 값입니다. 엔진이 token을 만든 정확한 시각이나 개별 prefill chunk의 실행 시간은 아닙니다.

## Part A. 손 계산 (GPU 불필요)

이론 §2의 공식으로 아래 상황의 이번 iteration 승인 요청 수를 계산하세요. 과정을 보이세요.

- pool 40,000 token, 빈 슬롯 20,000, evictable 캐시 5,000
- running 요청 20개, 각각 `max_new_tokens = 2048`, 이미 500 token 생성, `new_token_ratio = 0.3`
- 대기 요청: 입력 300 token, `max_new_tokens = 2048` 짜리가 50개 (캐시 hit 없음)
- `max_prefill_tokens = 16384`, `chunked_prefill_size = 4096`

1. 메모리 예산 기준 승인 수는?
2. `rem_input_tokens`와 `rem_chunk_tokens` 각각으로 몇 개까지 온전히 처리할 수 있나요? 어느 쪽이 먼저 막히나요?
3. 같은 대기 요청들이 `ignore_eos=True`(running 요청들도 전부)였다면 승인 수는?

## Part B. 측정 (GPU)

수업의 16K 결과를 다시 쓰고, 8K 입력에서 `chunk1024`와 `chunk1024mx` 두 설정만 실행하세요. 수업에서 도착 시각이나 출력 길이를 조정했다면 같은 값을 이 실험에도 씁니다.

```bash
RESULT_DIR="$PWD/results/s04_homework" AGGRESSOR_IN=8000 \
  bash session04_scheduler/code/interference_sweep.sh chunk1024 chunk1024mx
```

| 긴 요청의 입력 길이 | 설정 | worst-gap mean / max (ms), 1차 | pooled p99 (ms), 보조 | 가해자 TTFT (ms) |
|---:|---|---:|---:|---:|
| 8000 (과제) | chunk1024 | | | |
| 8000 (과제) | chunk1024mx | | | |
| 16000 (수업) | chunk1024 | | | |
| 16000 (수업) | chunk1024mx | | | |

원본 CSV에는 `aggressor_in`, `victim_in`, `victim_out`, `aggressor_at`, `run_id`가 함께 저장됩니다. 두 입력 길이를 손으로 열을 맞춰 붙이지 말고 아래 명령 한 번으로 join·SLO 판정·그래프를 만드세요.

```bash
python3 session04_scheduler/code/analyze_interference.py \
  results/s04_homework/s04_interference.csv results/s04_interference.csv \
  --slo-worst-gap-ms 100 \
  --out results/s04_homework/s04_slo.csv --plot figures/s04_slo.png
```

실험은 서버 기동 두 번이면 됩니다. 다른 chunk 크기나 interval은 여유가 있을 때 추가하세요. 위 선택 명령은 설정당 한 run씩 넣은 Part B 데이터에 적용합니다. 반복 실행은 같은 `interference.py` 인자에 `--run-id r2`, `--run-id r3`처럼 다른 ID를 붙여 보관하고, 반복별 값과 변동을 따로 비교하세요. 한 번의 최솟값을 대표 성능으로 보고하지 마세요.

## Part C. 분석

1. **SLO 그래프와 선택**: `s04_slo.png`의 위 패널(worst-gap max)로 합격 여부를 확인하고, 통과한 설정 중 가해자 TTFT가 가장 짧은 것을 입력 길이별로 고르세요. 아래 패널의 pooled p99가 1차 지표와 반대로 움직였는지도 적으세요. 만족하는 설정이 없으면 고르지 말고 그 사실을 보고합니다.
2. **타임라인**: 설정 하나를 골라 아래 명령을 실행하세요. 가해자 요청 전후에 나타난 긴 공백의 시간상 연관을 설명하고, 해당 피해자 번호와 관측 구간을 적으세요.

   ```bash
   python3 session04_scheduler/code/plot_timeline.py \
     results/s04_timeline_chunk1024.json results/s04_timeline_chunk1024mx.json \
     --out figures/s04_itl_timeline.png
   ```

   타임라인의 점과 수직선은 **요청을 보낸 쪽의 관찰 시각**입니다. SSE chunk가 여러 token을 함께 실어 올 수 있으므로 이 자료만으로 "스파이크 높이 = chunk 하나의 prefill 시간"이라고 결론 내릴 수 없습니다. Session 1의 단독 TTFT 곡선도 가설을 만드는 참고일 뿐 증명이 아닙니다.
3. **서버 측 교차 검증**: 더 강한 귀속을 하려면 같은 run의 `logs/server_chunk1024*.log`에서 연속 `Prefill batch`와 decode 재개 순서를 확인하세요. "한 chunk의 시간"까지 주장하려면 request ID와 extend/forward trace 등 서버 측 시간 근거를 추가하고, 어떤 근거가 있어서 그런 결론이 가능한지 쓰세요. 로그만으로 부족하면 부족하다고 적는 것이 정답입니다.
4. 두 입력 길이에서 mixed를 켰을 때 TTFT와 기존 요청의 최악 간격이 각각 얼마나 바뀌었나요? 관찰한 값이 예측과 다를 경우에는 먼저 `스트리밍 중 n/16`으로 요청이 겹쳤는지 확인하세요. 팀장에게 추천할 설정과 근거, 비용·실패 조건을 3문장으로 쓰세요.

## Part D. 코드 리딩 (GPU 불필요)

1. `managers/schedule_policy.py`의 `PrefillAdder._select_prefill_admission`에서 `NO_TOKEN`을 반환하는 경로를 찾아, 어떤 조건에서 그런지 코드 인용과 함께 설명하세요.
   그리고 `managers/scheduler.py`의 `get_next_batch_to_run` / `_should_defer_prefill`을 읽고, `chunked_req`가 남아 있을 때 decode가 언제 실행되는지 설명하세요.
2. `_get_running_request_total_token_offset`을 읽고, `ignore_eos`가 왜 다르게 취급되는지 자기 말로 설명하세요.
3. `managers/schedule_batch.py`의 `_get_decode_retraction_order`가 정렬하는 키를 쓰고, "생성을 많이 한 요청을 제거하면 안 되는 이유"를 설명하세요.

## 채점 기준 (10점)

| 항목 | 점수 |
|---|---:|
| Part A 계산 | 2 |
| Part B 측정 재현성과 원본 메타데이터 | 2 |
| Part C worst-gap SLO 선택 + p99 비교 + 증거의 한계 | 3 |
| Part D 코드 리딩 | 2 |
| GPU 기록 | 1 |

## 다음 회차 발표

추천 설정이 서로 다른 2–3명. "같은 데이터를 보고 왜 다른 설정을 골랐는가"를 토론합니다.
