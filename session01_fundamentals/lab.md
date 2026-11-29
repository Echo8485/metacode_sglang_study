# Session 1 실습 — 직접 짠 decode loop와 첫 SGLang 서버

> **55분 라이브 경로:** 필수 0·1·3·5. HF `generate()`와 SGLang의 공정한 비교는 [과제 Part C](assignment.md#part-c-측정-gpu-필요)에서 둘 다 실행합니다.
>
> 라이브 실습 45분 + 이동·질문 10분 / 결과물: `results/s01_manual.csv`, `logs/server_baseline.log`, `logs/env.txt`. 아래 시간과 GPU 예산 $0.9는 RTX 4090 목표이며 아직 학생 하드웨어에서 검증하지 않았습니다.

| # | 실습 | 시간 | 핵심 관찰 |
|---|---|---|---|
| 0 | Pod 준비 | 10분 | driver ≥ 580, SGLang 0.5.23 |
| 1 | 직접 짠 decode loop | 15분 | prefill ∝ 입력 길이, batch와 decode 처리량 |
| 2 | HF `generate()` 기준선 | **과제** | SGLang과 같은 batch·입출력 길이로 필수 비교 |
| 3 | 첫 SGLang 서버 | 12분 | 시작 로그, native / streaming / OpenAI API |
| 4 | 같은 workload를 SGLang으로 | **과제** | HF와 같은 조건의 batch makespan·throughput |
| 5 | 정리 & Terminate | 8분 | 결과 다운로드 → **Terminate** |

---

## 0. Pod 준비 (10분)

[docs/runpod_guide.md](../docs/runpod_guide.md) 순서대로 RTX 4090 · **CUDA 13.0+ 필터** · Container Disk 40 GB를 준비합니다.

```bash
cd /workspace
git clone --branch main https://github.com/mlleo/metacode_sglang_study.git
cd metacode_sglang_study
bash common/setup_pod.sh          # 끝나면 logs/env.txt 생성
```

설치를 기다리는 동안 **lecture.md의 예측 질문 4개에 숫자로 답을 적어 두세요.**

---

## 1. 직접 짠 decode loop (15분)

`code/manual_decode.py`는 `generate()`를 쓰지 않고 prefill 1번 + 후속 decode를 손으로 돌리며 각각의 시간을 잽니다. `run()` 안의 두 `model(...)` 호출이 각각 prefill과 decode입니다.

```bash
python3 session01_fundamentals/code/manual_decode.py \
  --out-len 64 --out results/s01_manual.csv
```

처음 출력되는 weight와 이론 하한을 노트에 적습니다. RTX 4090의 단순 대역폭 모델에서는 약 `3.44 GB / 1008 GB/s = 3.41 ms/step`입니다. 이 값은 실측이 아니라 가정에 따른 계산입니다.

### 관찰 표

| experiment | batch | in_len | prefill_ms | decode_step_ms_p50 | decode_tok_per_s |
|---|---:|---:|---:|---:|---:|
| batch | 1 | 512 | | | |
| batch | 8 | 512 | | | |
| batch | 32 | 512 | | | |
| inlen | 1 | 128 | | | |
| inlen | 1 | 512 | | | |
| inlen | 1 | 2048 | | | |
| nocache | 1 | 512 | | | |

### 해석 질문

1. 입력 128 → 2048에서 prefill_ms와 decode_step_ms는 각각 몇 배인가요? 예상과 다르면 같은 지점을 한 번 더 재어 반복되는지 확인합니다.
2. batch 1 → 32에서 decode_step_ms와 decode_tok_per_s는 각각 몇 배인가요? step 시간이 32배보다 적게 늘었다면 weight 재사용으로 설명해 보세요.
3. batch=1 decode_step_ms를 이론 하한과 비교하세요. 차이를 만들 수 있는 CPU 준비, 커널 launch, attention, sampling을 구분해 적습니다.
4. nocache에서는 매 step 무엇을 다시 계산하나요? 출력이 64가 아니라 1024라면 차이가 어떻게 커질까요?

> 이 스크립트는 step마다 `torch.cuda.synchronize()`를 부릅니다. CUDA 완료 시점을 맞추는 대신 측정 overhead도 생깁니다. `decode_tok_per_s`는 **prefill과 첫 출력을 뺀 후속 decode forward**만의 처리량이므로 SGLang 요청 전체 처리량과 직접 비교해 엔진 우위를 주장하면 안 됩니다.

---

## 2. HF `generate()` 기준선 — 과제에서 필수

수업에서 이 항목을 생략한 채 “SGLang이 더 빠르다”고 결론 내리지 않습니다. 과제에서 [HF generate와 SGLang을 같은 batch·입력 512·출력 64로 실행](assignment.md#part-c-측정-gpu-필요)한 뒤 비교합니다.

---

## 3. 첫 SGLang 서버 (12분)

### 3-1. 서버 띄우기

```bash
bash common/launch.sh baseline
```

다른 터미널에서 시작 로그를 봅니다.

```bash
tail -f logs/server_baseline.log
# 로그에서 시작 설정 찾기
grep -E "Load weight end|KV Cache is allocated|max_total_num_tokens=|CUDA graph end" \
  logs/server_baseline.log
```

| 로그 항목 | 값 | 의미 |
|---|---|---|
| `Load weight end. ... mem usage=` | | weight가 차지한 GPU 메모리 |
| `KV Cache is allocated. #tokens:` | | KV pool token 수 |
| `max_total_num_tokens=` | | scheduler가 쓰는 token 예산 |
| `chunked_prefill_size=` | | prefill chunk 크기 |
| `max_running_requests=` | | 동시 decode 요청 상한 |
| `Capture target decode CUDA graph end. bs=[...]` | | graph를 녹화한 batch 크기 |

`#tokens`를 손계산과 비교합니다.

```bash
python3 common/kvcalc.py Qwen/Qwen3-1.7B --params-b 1.72
```

### 3-2. 요청 보내기

```bash
python3 session01_fundamentals/code/first_requests.py
```

1. **native `/generate`**: `meta_info.prompt_tokens`, `cached_tokens`를 확인합니다.
2. **streaming**: 클라이언트가 관찰한 TTFT와 ITL을 HF forward 시간과 구분합니다.
3. **OpenAI 호환 API**: `base_url`만 바꿔 같은 서버에 붙는지 확인합니다.
4. **8개 순차 vs 동시**: 서버 로그에서 batch 합류를 확인합니다.

```bash
grep 'Decode batch, #running-req: 8,' logs/server_baseline.log | tail -3
ps -eo pid,comm,args | grep -E "sglang" | grep -v grep
```

`sglang::scheduler`, `sglang::detokenizer`와 `#running-req`를 Session 2의 프로세스·batch 개념과 연결합니다.

---

## 4. 같은 workload를 SGLang으로 — 과제에서 필수

과제에서 두 CSV를 만든 뒤 다음 열을 비교합니다.

| 열 | 정확한 측정 범위 |
|---|---|
| `batch_makespan_s` | batch의 마지막 요청까지 걸린 전체 시간. 개별 요청 E2E가 아님 |
| HF `batch_makespan_s` | `generate()` 직전 → GPU에서 batch 완료. 모델 로딩·입력 ID 생성 제외 |
| SGLang `batch_makespan_s` | 클라이언트 제출 → 마지막 HTTP 응답 완료. 네트워크·서버 대기·detokenize 포함 |
| `output_tok_per_s` | `batch × out_len ÷ batch_makespan_s` |
| `ttft_ms_p50`, `itl_ms_p50` | SGLang 요청별 스트림 관찰값. batch makespan과 다른 지표 |

두 엔진의 측정 경계가 완전히 같지는 않으므로 결과에는 HTTP 포함 여부를 함께 씁니다. 그래도 수동 decode forward만 비교하는 것보다 같은 일의 전체 완료 시간을 맞춘 비교입니다.

---

## 5. 정리 & Terminate (8분)

```bash
bash common/stop.sh
tar czf s01_$(date +%m%d).tgz results logs
```

1. `s01_MMDD.tgz`를 Pod 밖으로 가져갑니다.
2. RunPod 콘솔 → Pods → **Terminate** → 목록에서 사라졌는지 확인합니다.
3. `templates/gpu_usage_log.csv` 형식으로 실제 시간·비용을 기록합니다.

과제 측정 후 그래프와 스키마 병합 명령은 [assignment.md](assignment.md)에 있습니다.

## 트러블슈팅

| 증상 | 해결 |
|---|---|
| `manual_decode.py`에서 `logits_to_keep` 관련 TypeError | `setup_pod.sh`가 설치한 환경(SGLang 0.5.23 → transformers 5.x)에서 실행 |
| HF 실행 중 OOM | 다른 프로세스가 GPU를 잡고 있음 → `bash common/stop.sh` |
| `launch.sh`가 “이미 서버가 떠 있습니다” | `bash common/stop.sh` 후 다시 실행 |
| `first_requests.py`에서 `chat_template_kwargs` 오류 | 해당 키를 지우고 실행 |
