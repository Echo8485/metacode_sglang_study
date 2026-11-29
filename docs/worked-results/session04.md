# 4. 긴 입력이 기존 스트림에 미치는 영향

## 측정 범위와 재현 명령

숫자는 **2026-11-29, H100 80GB 1장, Qwen3-1.7B, SGLang 0.5.23** 참고 실행입니다. RTX 4090의 지연·처리량·SLO 통과 여부·수업 시간·$20 예산을 이 값으로 판정하지 않습니다. 100 ms는 이 과제에서 선택 규칙을 연습하기 위한 기준이며, 학생 하드웨어에서는 자기 측정으로 다시 확인해야 합니다.

```bash
# 수업 16K: victim 16개, 입력 256, 출력 768, aggressor는 0.5초에 한 번
AGGRESSOR_AT=0.5 VICTIM_OUT=768 \
  bash session04_scheduler/code/interference_sweep.sh chunk1024 chunk1024mx

# 과제 8K: victim과 시각은 같게 두고 긴 입력만 변경
RESULT_DIR="$PWD/results/s04_homework" AGGRESSOR_IN=8000 \
  AGGRESSOR_AT=0.5 VICTIM_OUT=768 \
  bash session04_scheduler/code/interference_sweep.sh chunk1024 chunk1024mx

# 8K+16K join, worst-gap SLO 판정, TTFT 선택, 두 패널 그래프
python3 session04_scheduler/code/analyze_interference.py \
  results/s04_homework/s04_interference.csv results/s04_interference.csv \
  --slo-worst-gap-ms 100 \
  --out results/s04_homework/s04_slo.csv --plot figures/s04_slo.png

# client 관찰 타임라인
python3 session04_scheduler/code/plot_timeline.py \
  results/s04_timeline_chunk1024.json results/s04_timeline_chunk1024mx.json \
  --out figures/s04_itl_timeline.png

# 강사 시연 retraction
bash session04_scheduler/code/retraction_sweep.sh 30000
```

네 interference 실행 모두 긴 요청이 도착했을 때 `스트리밍 중 16/16`이었습니다. 이 확인이 없으면 두 설정의 간섭 조건이 성립하지 않으므로 비교하지 않습니다. CSV와 timeline에는 `aggressor_in`, `victim_in`, `victim_out`, `aggressor_at`, `run_id`를 남깁니다.

## 1. 왜 pooled p99만으로 고르지 않는가

[8K 원본 CSV](data/s04_homework_interference.csv)와 [16K 원본 CSV](data/s04_interference.csv)입니다. `worst-gap mean`은 피해자마다 가장 긴 간격을 하나씩 뽑아 평균한 값, `worst-gap max`는 그중 최댓값입니다. 두 값은 연속 `token_times`의 **SSE chunk 도착 시각 차이**를 그대로 사용하며, pooled `itls`처럼 chunk 내 token 수로 나누지 않습니다.

| 긴 입력 | 설정 | worst-gap mean (ms), 1차 | worst-gap max (ms), 1차 | pooled p99 (ms), 보조 | 가해자 TTFT (ms) |
|---:|---|---:|---:|---:|---:|
| 8000 | chunk1024 | 62.5178 | 62.6817 | 3.7180 | 71.2279 |
| 8000 | chunk1024mx | 10.9800 | 11.2015 | 5.9127 | 72.3840 |
| 16000 | chunk1024 | 148.9704 | **149.1667** | **3.6137** | 159.0015 |
| 16000 | chunk1024mx | 13.6838 | **13.8739** | **9.4632** | 163.1775 |

100 ms worst-gap max SLO를 적용하면 8K는 둘 다 통과하므로 TTFT가 짧은 `chunk1024`를 고릅니다. 16K는 `chunk1024`가 149.167 ms로 실패하고 `chunk1024mx`만 통과합니다. 구 p99≤100 ms 기준이라면 넷 모두 통과하여 16K에서도 TTFT가 짧은 OFF를 골랐을 것입니다. **한 피해자의 149.2 ms 공백을 놓친 채 같은 결론을 내리는 셈입니다.**

16K에서 mixed는 최악 간격을 `149.1667 / 13.8739 = 10.75배`, worst-gap 평균을 10.89배 줄였습니다. 대신 pooled p99는 3.614→9.463 ms로 2.62배 나빠졌고 가해자 TTFT는 4.1760 ms(2.63%) 늘었습니다. 8K도 최악 간격은 5.60배 줄었지만 p99는 3.718→5.913 ms로 늘고 TTFT는 1.1561 ms(1.62%) 늘었습니다. 긴 공백 하나가 여러 보통 길이의 step으로 바뀌면 max와 pooled p99가 반대로 움직일 수 있습니다. 어느 한쪽을 “성능”이라고 부르지 않고 SLO에 맞는 지표를 먼저 정해야 합니다.

## 2. 타임라인에서 말할 수 있는 것과 없는 것

[OFF timeline](data/s04_timeline_chunk1024.json)의 victim 6은 client 기준 `0.517990 → 0.667157 s` 사이 149.167 ms 공백이었습니다. 긴 요청의 client 시작은 0.503693 s, 첫 응답까지는 159.002 ms였습니다. [ON timeline](data/s04_timeline_chunk1024mx.json)의 최댓값은 victim 2의 13.874 ms였습니다.

이 자료로는 “긴 요청 직후 기존 스트림의 긴 공백이 관찰됐다”까지 말할 수 있습니다. **공백 = 1,024-token chunk 한 번의 prefill 시간**이라고는 말할 수 없습니다.

- 시각은 SSE chunk가 client에 도착한 시간이지 엔진이 token을 생성한 시간이 아닙니다.
- 가해자 `arrive_s`도 서버 admission이 아니라 client 요청 시작입니다.
- 여러 token이 한 SSE chunk에 오면 공통 client가 간격을 token 수로 나눕니다. 개별 engine token 시간을 복원할 수 없습니다.
- 이 raw 묶음에는 각 공백과 request ID·개별 extend 커널을 정확히 연결한 서버 trace가 없습니다. 따라서 한 chunk 시간으로 귀속하지 않습니다.

더 강한 주장이 필요하면 같은 run의 서버 로그에서 `Prefill batch`와 decode 재개 순서를 먼저 확인하고, request ID가 있는 extend/forward trace로 chunk별 서버 시간을 측정해야 합니다. Session 1의 단독 TTFT 곡선과 비교하는 것은 가설을 만드는 방법이지 증명이 아닙니다.

## 3. 과제 A 손계산

```text
사용 가능 메모리 = free 20000 + evictable 5000 = 25000
running 예약     = 20 × (2048 − 500) × 0.3 = 9288
rem_total        = 25000 − 9288 = 15712
새 요청 비용     = 입력 300 + max_new 2048 = 2348
메모리 기준       = floor(15712 / 2348) = 6개
                   (6개는 14088, 7개는 16436이라 초과)
rem_input 기준    = floor(16384 / 300) = 54개
rem_chunk 기준    = floor(4096 / 300) = 13개
```

따라서 세 제한 중 메모리가 먼저 걸려 6개입니다. running까지 `ignore_eos=True`이면 예약은 `20 × 1548 = 30960`이 되어 `25000 − 30960 = −5960`이므로 새 요청을 받을 수 없습니다.

## 4. Retraction: 제거 성공과 성능 실패를 같이 읽기

[부하 CSV](data/s04_retract.csv), [로그 집계](data/s04_retraction_log_summary.txt), [비율 변경 로그](data/s04_retraction_excerpt.txt)입니다. 세 조건 모두 요청 128개, 출력 평균 1,024 token이었습니다.

| tag | running max | retract events | sum_new_token | wall (s) | output tok/s | p50 TTFT (ms) |
|---|---:|---:|---:|---:|---:|---:|
| eos | 53 | 25 | 22737 | 14.0749 | 9312.4435 | 3369.2502 |
| eos_cons2 | 51 | 24 | 22631 | 14.0571 | 9324.2453 | 3365.5565 |
| fixed | 28 | 0 | 3843 | 16.2755 | 8053.3277 | 6656.6397 |

첫 retraction에서 예약 비율이 `0.0980 → 0.5439`로 상승한 것은 낙관적 승인을 조정하는 증거입니다. `fixed`는 retraction 0이라는 목표는 달성했지만, 이 실행에서 wall은 `eos`보다 15.63% 길고 output throughput은 13.52% 낮으며 p50 TTFT는 97.57% 높았습니다. “retraction이 없으니 항상 좋다”는 결론이 틀린 이유입니다.

`eos_cons2`도 25→24회로 줄었을 뿐, 보수성 2.0이 retraction을 충분히 억제하지 못했습니다. wall과 TTFT가 `eos`와 거의 같은 이 한 번의 실행으로 2.0의 우위를 주장할 수도 없습니다. 초기 예약만 보지 말고 decay 이후와 retraction 뒤 비율, 다시 prefill한 양, 대기 시간까지 읽어야 합니다. 실패한 스크립트는 `trap`으로 서버를 종료해 다음 arm에 이전 서버가 남지 않게 했습니다.

## 5. 선택 실습 overlap scheduling

[별도 H100 참고 CSV](data/s04_overlap.csv)에서 Qwen3-0.6B, 동시성 16은 overlap ON/OFF 순서로 output throughput 8512.271/5970.7758 tok/s, ITL p95 2.1811/2.9989 ms였습니다. 반대로 TTFT p95는 25.5222/20.0387 ms로 ON이 나빴습니다. 처리량과 ITL 개선만 보고 모든 사용자 지연이 좋아졌다고 말하지 않습니다. 작은 모델의 한 번 실행이며 RTX 4090이나 1.7B 결과로 일반화하지 않습니다.

## 6. 과제 D 코드 리딩

1. `_select_prefill_admission`에서 `_check_prefill_budget`이 필요한 슬롯을 승인하지 않으면 `NO_TOKEN`입니다. chunk 예산만 부족한 분기는 `OTHER`일 수 있으므로 구분합니다. `get_next_batch_to_run`은 남은 `chunked_req`를 곧바로 decode에 합치지 않고, 새 prefill 계획이 없거나 `_should_defer_prefill`이 decode를 보호할 때 running 요청으로 decode batch를 만듭니다. [승인 분기](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/managers/schedule_policy.py#L1477-L1510) · [batch 선택](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/managers/scheduler.py#L3642-L3725)
2. `_get_running_request_total_token_offset`에서 `ignore_eos`는 비율 1.0을 사용합니다. 일찍 EOS로 끝나지 않으므로 남은 생성량을 `new_token_ratio`로 낮춰 잡지 않습니다. [예약 코드](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/managers/schedule_policy.py#L727-L736)
3. 기본 retraction 키는 `(생성 길이, -원래 입력 길이)`입니다. 내림차순으로 정렬한 뒤 끝에서 빼므로 생성이 적은 요청, 그중 입력이 긴 요청을 먼저 뺍니다. 많이 생성한 요청을 되돌리면 복구 비용과 사용자 중단이 커집니다. [retraction 정렬](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/managers/schedule_batch.py#L3274-L3308)
