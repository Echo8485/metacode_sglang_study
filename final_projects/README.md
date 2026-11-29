# 최종 프로젝트 실행 가이드

[과제 일정과 채점 기준](../session06_benchmark_production/final_project.md)을 읽되, **correctness 판정은 아래 4절의 현재 runner 계약을 따르세요.** 이 디렉터리의 runner는 기준 서버 기동, 트래픽 생성, 요청별 text 보존, 원시 데이터 수집, 서버 종료를 처리합니다. 학생 기준 장비는 RTX 4090이고 H100 예시는 별도로 표시합니다.

## 0. 무작위 균등 배정

강사는 선호도 없이 학생 ID와 공지한 seed만 사용합니다. ID를 무작위로 섞은 뒤 `prefix → mixed → batch` 순으로 순환 배정하므로 인원 차이는 최대 1명입니다.

```bash
python3 final_projects/allocate.py --seed 2027 student-a student-b student-c student-d student-e student-f \
  > results/final/allocation.json
```

배정 JSON과 seed를 공지하고 보관합니다. 각 학생은 배정된 한 트랙을 독립적으로 분석·최적화합니다.

## 1. 어떤 트래픽을 보내나

| 트랙 | `standard` | `stress`에서 바꾸는 것 | 판정 |
|---|---|---|---|
| `prefix` | 요청 96개, client 동시성 32, 입력 2,048 중 공유 prefix 1,536, 출력 64, prefix 그룹 8개 | 그룹을 24개로 늘려 같은 pool에 더 많은 prefix가 경쟁하게 합니다. | 모두 완료한 조건에서 p95 TTFT가 짧은 설정. `cache_hit_rate`, `uncached_input_tokens`, output tok/s와 numerical divergence를 함께 보고합니다. |
| `mixed` | 채팅 16개(입력 256, 출력 512)가 시작한 뒤 문서 1개(입력 16,000, 출력 8)를 본냅니다. | 문서 2개를 함께 본냅니다. | 채팅 p99 ITL과 최장 출력 청크 공백이 한도 안인 설정에서 문서 평균 TTFT가 짧은 설정. 실제 겹침, 타임라인, numerical divergence를 확인합니다. |
| `batch` | 요청 96개를 하나의 작업으로 올립니다. client worker 32개, 입력 512, 출력 128입니다. | 네 요청 중 하나의 출력만 384로 늘립니다. | 전체 작업이 마감 안에 끝나는 설정에서 output tok/s가 높은 조건. `wall_s`, `job_finish_s_p95`, numerical divergence를 읽습니다. |

`mixed`는 채팅 16개의 첫 출력 청크가 도착한 뒤 25 ms에 문서 요청을 본냅니다. 각 문서 요청이 시작할 때 채팅의 최소 75%가 실제로 스트리밍 중이어야 유효합니다. `chat_itl_ms_p99`는 토큰 간격 추정치, `chat_gap_ms_max`는 실제 청크 도착 사이의 최댓값입니다.

`batch`에서 worker를 기다린 시간도 작업 시간에 포함됩니다. 요청별 `http_e2e_ms_p95`는 HTTP 전송부터 받기까지이고, 마감은 배치 전체의 `wall_s`에 적용합니다.

## 2. 5주차 필수 pilot — GPU 없이 연결 확인

로컬에 Python 3.11 이상과 `requests`를 설치합니다. 그래프를 그리려면 `matplotlib`도 설치합니다. 저장소 루트에서 실행하세요.

```bash
python3 -m pip install requests matplotlib
python3 common/mock_server.py --port 30000
```

다른 터미널에서 본인 트랙으로 바꿔 실행합니다. 결과 경로는 새 이름을 사용하세요.

```bash
python3 final_projects/run.py mixed --profiles pilot \
  --mock-url http://127.0.0.1:30000 --out results/final/mock-mixed
python3 final_projects/analyze.py results/final/mock-mixed
```

`smoke-only`와 `raw/`를 확인하고 `milestones.md`에 경로를 적습니다. mock은 요청 처리와 파일 생성 확인에 쓰며 GPU 기록과 같은 결과 폴터에 두지 않습니다. 마치면 첫 터미널에서 `Ctrl-C`로 끕니다.

## 3. RTX 4090 baseline pilot과 자기 후보 추가

[RunPod 가이드](../docs/runpod_guide.md)에 따라 준비합니다. 기본 모델은 Qwen3-1.7B revision으로 고정됩니다. [모델 revision](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e)

```bash
bash common/setup_pod.sh
python3 final_projects/run.py prefix --profiles pilot --out results/final/prefix-pilot
```

이 **GPU baseline pilot은 5주차 필수 milestone**입니다. `manifest.json`, `runs.csv`, raw 요청의 `text`·`output_sha256`과 실패 기록을 남깁니다.

[configs.json](configs.json)의 후보들은 **강사 시작 예시**이며 고를 수 있는 정답 목록이 아닙니다.

| 트랙 | `baseline` | 강사 시작 예시 1 | 강사 시작 예시 2 |
|---|---|---|---|
| `prefix` | FCFS + LRU | `lpm` · LPM + LRU | `lfu` · FCFS + LFU |
| `mixed` | chunk 1,024 | `mixed_chunk` · mixed prefill | `decode_interval` · prefill 다음 decode 간격 1 |
| `batch` | server running limit 8 | `cap16` · 16 | `cap32` · 32 |

각 학생은 JSON을 복사해 **자기 후보를 최소 하나 추가하고 직접 평가**해야 합니다. 아래 `mine` 자리에 자기 가설의 인자를 넣으세요. 제공 `lpm` 등은 탐색 대조군으로 함께 실행할 수 있지만, 그대로 최종 자기 후보가 될 수 없습니다.

```bash
mkdir -p results/final
cp final_projects/configs.json results/final/my_configs.json
# my_configs.json의 prefix.configs에 baseline과 다른 mine을 추가한 뒤:
python3 final_projects/run.py prefix --config-file results/final/my_configs.json \
  --configs baseline,lpm,mine --profiles standard --seeds 11 --out results/final/prefix-screen
```

기준선과 후보가 다른 점을 한 줄로 적습니다. 모델과 HTTP 주소는 전 조건에서 같게 유지합니다. [SGLang v0.5.23 스케줄링 인자](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/arg_groups/fields/schedule.py) · [캐시 인자](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/arg_groups/fields/memory.py)

## 4. Correctness는 flag admission과 numerical divergence 보고로 검증합니다

이 프로젝트의 "lossless"는 **모델·가중치·정밀도·입력을 바꾸지 않고 scheduling/execution만 바꾼다**는 뜻입니다. greedy decoding이라도 GPU 커널, batch composition, 서버 간 실행 순서가 달라지면 exact text가 달라질 수 있습니다. 실제 H100의 full `prefix standard` seed 11 비교에서 baseline과 LPM은 96개 중 7개 text가 달랐고, **같은 scheduling config의 baseline-only repeat에서도 3개(idx 31, 34, 85)가 달랐습니다.** 따라서 cross-run exact text equality를 correctness 불변조건으로 쓰지 않습니다.

### 서버를 켜기 전: 허용 목록

`run.py`는 결과 디렉터리 생성이나 server launch보다 먼저 common과 candidate의 모든 인자를 검사합니다. 제공 설정과 다음의 검토된 값/스위치만 허용합니다.

- Scheduling: `--schedule-policy`, `--schedule-conservativeness`, `--max-running-requests`, `--max-prefill-tokens`, `--chunked-prefill-size`, `--prefill-decode-interval`, `--enable-mixed-chunk`
- KV/cache: `--radix-eviction-policy`, `--max-total-tokens`, `--mem-fraction-static`, `--page-size`, `--disable-radix-cache`
- CUDA graph: `--cuda-graph-bs-decode 1 2 4 …`, `--cuda-graph-max-bs-decode`, `--disable-cuda-graph`

`--quantization`, `--quantization-param-path`, `--torchao-config`, `--dtype`처럼 출력 품질이나 모델 계산을 바꾸는 인자는 거부합니다. 목록에 없는 인자도 거부하므로 새 backend나 model override를 허용 목록 우회에 쓸 수 없습니다. `--model`, `--model-path`, `--revision`, `--host`, `--port`, `--log-level` takeover도 계속 금지합니다. 모델과 주소는 runner가 고정합니다.

### 실행한 뒤: 원시 무결성과 divergence 수치

runner는 raw `requests[]`에 요청 `idx`, 원래 `text`, UTF-8 text의 `output_sha256`을 공백·개행까지 보존합니다. runner와 `analyze.py`는 같은 profile·seed의 baseline과 candidate에 대해:

1. workload hash, 완료 수, raw 요청 수와 `idx` 집합이 같은지 확인하고, 어긋나면 중단합니다.
2. 저장한 `output_sha256`이 정확한 text에서 다시 계산한 hash와 같은지 확인하고, 손상됐으면 중단합니다.
3. 요청별 text/hash를 비교해 **`output_mismatch_count`, `output_comparisons`, `output_match_percent`를 계산합니다.** text가 달라도 분석을 중단하지 않습니다.

이 세 열은 모든 `runs.csv` run에 저장하고, `summary.csv`에서는 profile·config별로 합산하며, 분석 표준 출력에도 표시합니다. 100%는 **그 campaign에서 관찰한 일치**일 뿐 앞으로의 exact equality를 보증하지 않습니다. 100% 미만은 자동 합격도 자동 기각도 아니며, mismatch idx와 raw text를 조사하고 numerical-divergence 증거로 보고해야 합니다. `pass`는 트랙 SLO만 통과했다는 뜻이며 exact output equality나 출력 품질 승인이 아닙니다. 성능 verdict에 "출력이 정확히 같으므로 lossless"라고 쓰지 마세요.

## 5. 한 자기 후보를 확인하고 stress 결과 읽기

탐색에 쓰지 않은 seed로 기준선과 자기 후보를 세 번씩 측정합니다.

```bash
python3 final_projects/run.py prefix --config-file results/final/my_configs.json \
  --configs baseline,mine --profiles standard,stress \
  --seeds 22,33,44 --order paired --out results/final/prefix-confirm
```

`--order paired`는 각 seed에서 설정 순서를 번갈아 바꿉니다. 기본 `grouped`는 설정마다 한 번만 기동하므로 기동 순서와 환경 변화가 결과에 섞일 수 있다는 한계를 적습니다. 각 측정 전에 가장 긴 입력으로 별도 요청을 본내 prefill을 워밍업하고 cache를 비웁니다.

GPU 실험이 끝나면 결과를 다운로드하고 **Terminate**합니다. 아래 분석은 로컬 저장소에서 실행합니다.

```bash
python3 final_projects/analyze.py results/final/prefix-confirm \
  --chat-itl-ms 100 --chat-gap-ms 100 --deadline-s 12 \
  --csv results/final/prefix-confirm/summary.csv --plot results/final/prefix-confirm/summary.png
python3 final_projects/extract_log.py results/final/prefix-confirm mine standard 22 \
  > results/final/mine-standard-s22.log
python3 common/logparse.py results/final/mine-standard-s22.log
```

예시 한도 100 ms·12초를 그대로 쓰지 말고 반에서 공지한 값을 **후보를 보기 전에** `milestones.md`와 `run.sh`에 고정합니다. 한 번이라도 한도를 넘으면 해당 조건은 실패입니다. 작은 리허설은 `smoke-only`입니다. 반복 세 개의 95% 구간은 후보−기준선의 짝별 차이로 계산하며, `prefix`·`mixed`는 음수가 지연 단축, `batch`는 양수가 처리량 증가입니다.

`mixed` 타임라인은 같은 seed·profile의 두 조건에서 비교합니다.

```bash
mkdir -p figures/final
python3 session04_scheduler/code/plot_timeline.py \
  results/final/mixed-confirm/raw/{baseline,mine}_standard_s22.timeline.json \
  --gap-label "SSE chunk gap (ms)" --out figures/final/mixed-timeline.png
```

## 6. 제출용 한 명령과 결과 점검

[submission_run.sh](submission_run.sh)를 `submissions/final/<github-id>/run.sh`로 복사하고 track, **자기 candidate**, seed와 사전 한도를 수정합니다. 기본값은 제공 예시가 아닌 `mine`이므로, 자기 후보가 들어 있는 custom config를 두 번째 인자로 전달해야 합니다. 스크립트는 실행 후 같은 한도로 분석하여 `summary.csv`와 `summary.png`까지 만듭니다.

```bash
bash submissions/final/<github-id>/run.sh \
  submissions/final/<github-id>/results/confirm \
  submissions/final/<github-id>/my_configs.json
```

문제를 찾을 때는 다음 순서를 사용합니다.

1. `manifest.json`에서 GPU, 모델, 실행 버전, 허용 목록을 통과한 플래그, seed를 확인합니다. `runs.csv`에서 입력 해시·완료 수·divergence 세 열을 확인하고 raw의 저장 hash 무결성 검증 오류가 없었는지 봅니다.
2. 트랙의 성공 기준을 적용합니다. 넘어선 run의 seed와 값을 적고, 구간이 0 근처에 넓게 걸치면 순위에 확신을 두지 않습니다.
3. `extract_log.py`로 같은 run을 잘라 `prefix`는 `#cached-token`·`#new-token`, `mixed`는 문서 도착과 청크 공백, `batch`는 `#running-req`·`#queue-req`를 확인합니다.
4. 시작 실패나 요청 오류는 `logs/`와 `raw/`에서 조사하고 새 출력 경로로 다시 실행합니다. 실패 campaign에 `runs.csv`가 없는 것은 정상이며 실패 기록 자체는 보고서에 남깁니다.

[실제 실패를 포함한 capstone 작성 예시](../docs/worked-results/project/capstone_example.md) · [트랙별 분석 예시](examples/README.md) · [보고서 템플릿](submission_template.md) · [강사 리허설](instructor.md)
