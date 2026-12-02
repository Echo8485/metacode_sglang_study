# Session 01 과제 — 숫자로 말하는 추론의 기초

- 제출자: 김지훈
- GitHub ID: Echo8485
- Branch: hw/s01-Echo8485
- 진행 상태: Part A, B 이론 계산 완료 / GPU 실험 예정

## 0. 한 줄 요약

모델별 KV Cache 및 Weight 메모리를 계산하고,
RTX 4090 환경에서 LLM 추론의 이론적 성능을 분석한다.
이후 Hugging Face generate()와 SGLang의 성능을 비교한다.

## 1. 실험 환경

- GPU: NVIDIA RTX 4090 (실험 예정)
- VRAM: 24 GiB
- Model: Qwen/Qwen3-1.7B
- Dtype: BF16
- SGLang 및 PyTorch 버전: 실험 후 기록
- logs/env.txt: 실험 후 첨부

## 2. 질문과 예측

### Part A. KV Cache 손계산

#### A-1. 모델별 설정

| 모델 | Layers | Q Heads | KV Heads | Head Dim | KV/token | Weight |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-1.7B | 28 | 16 | 8 | 128 | 112 KiB | 3.204 GiB |
| Qwen3-8B | 36 | 32 | 8 | 128 | 144 KiB | 15.274 GiB |
| Qwen2.5-7B-Instruct | 28 | 28 | 4 | 128 | 56 KiB | 14.175 GiB |

#### 계산 공식

KV Cache/token = 2 × Layers × KV Heads × Head Dim × 2 Bytes

Weight(GiB) = 전체 파라미터 수 × 2 / 1024³

#### Qwen3-1.7B

- KV = 2 × 28 × 8 × 128 × 2
- KV = 114,688 Bytes = 112 KiB
- Weight = 1.72 × 10⁹ × 2 / 1024³
- Weight = 약 3.204 GiB

#### Qwen3-8B

- KV = 2 × 36 × 8 × 128 × 2
- KV = 147,456 Bytes = 144 KiB
- Weight = 8.2 × 10⁹ × 2 / 1024³
- Weight = 약 15.274 GiB

#### Qwen2.5-7B-Instruct

- Head Dim = 3584 / 28 = 128
- KV = 2 × 28 × 4 × 128 × 2
- KV = 57,344 Bytes = 56 KiB
- Weight = 7.61 × 10⁹ × 2 / 1024³
- Weight = 약 14.175 GiB

#### A-2. KV Pool 및 최대 요청 수

Static Memory = 24 × 0.7 = 16.8 GiB

KV Pool = Static Memory - Weight

최대 요청 수 = floor(KV Pool Bytes / (4096 × KV Bytes/token))

| 모델 | KV Pool | 요청당 KV | 최대 요청 수 |
|---|---:|---:|---:|
| Qwen3-1.7B | 13.596 GiB | 448 MiB | 31 |
| Qwen3-8B | 1.526 GiB | 576 MiB | 2 |
| Qwen2.5-7B-Instruct | 2.625 GiB | 224 MiB | 12 |

요청별 계산:

- Qwen3-1.7B: floor(13.596 × 1024 / 448) = 31
- Qwen3-8B: floor(1.526 × 1024 / 576) = 2
- Qwen2.5-7B: floor(2.625 × 1024 / 224) = 12

실제 실행 환경에서는 추가 메모리와 스케줄러 제한 등이
존재하므로 위 결과는 단순화한 이론적 상한이다.

#### A-3. 8B 모델을 RTX 4090에 올리는 경우

Qwen3-8B는 BF16에서 약 15.274 GiB의 Weight 메모리를
사용하므로 KV Pool이 약 1.526 GiB만 남는다.
따라서 긴 Context 및 높은 동시성 처리에 제약이 발생한다.

해결 방법:

1. INT8 또는 INT4 양자화로 Weight 메모리를 줄인다.
2. 실행 안정성을 확인하며 mem_fraction_static을 조정한다.

#### A-4. Qwen3-8B가 MHA인 경우

KV Heads가 8개에서 32개로 증가한다고 가정한다.

KV/token = 2 × 36 × 32 × 128 × 2

= 589,824 Bytes = 576 KiB

4096 token의 요청 하나에 2.25 GiB가 필요하다.

기존 Weight를 고정하더라도 KV Pool은 약 1.526 GiB이므로
4096 token 요청의 최대 수용 개수는 0개이다.
실제 MHA 구조에서는 K/V projection Weight도 증가할 수 있다.

#### A-5. kvcalc.py 검산

실행 명령:

```bash
python3 common/kvcalc.py Qwen/Qwen3-1.7B --params-b 1.72
python3 common/kvcalc.py Qwen/Qwen3-8B --params-b 8.2
python3 common/kvcalc.py Qwen/Qwen2.5-7B-Instruct --params-b 7.61
```

Qwen2.5-7B-Instruct 검산 결과:

- KV/token: 57,344 Bytes
- Weight: 14.2 GiB
- KV Pool: 약 2.6 GiB
- 최대 저장 토큰: 49,157개

floor(49,157 / 4096) = 12개

나머지 두 모델의 실제 검산 출력도 확인한다.

### Part B. Roofline 손계산

#### B-1. Batch=1 Decode 이론 하한

RTX 4090 가정:

- BF16 연산 성능: 165 TFLOPS
- Memory Bandwidth: 1.0 TB/s
- Qwen3-1.7B Weight: 3.44 GB

Decode Time = Weight Bytes / Memory Bandwidth

= 3.44 × 10⁹ / 10¹²

= 0.00344초 = 3.44 ms

최대 처리량 = 1000 / 3.44

= 약 290.7 tokens/s

#### B-2. Compute-bound 전환점

Ridge Point = Peak Compute / Memory Bandwidth

= 165 × 10¹² / 10¹²

= 165 FLOPs/Byte

AI ≈ Batch라고 가정하면 Batch 165에서 경계에 도달하며,
그보다 큰 Batch에서는 선형 계층이 compute-bound가
될 것으로 예측한다.

#### B-3. Context 2K에서 KV 읽기량

Context Length = 2048 tokens

KV/token = 114,688 Bytes

KV 읽기량 = Batch × 2048 × 114,688 Bytes

| Batch | Weight Bytes | KV 읽기 Bytes |
|---:|---:|---:|
| 8 | 3.44 GB | 1,879,048,192 B |
| 32 | 3.44 GB | 7,516,192,768 B |
| 128 | 3.44 GB | 30,064,771,072 B |

Batch가 증가하면 Weight를 재사용할 수 있지만,
KV Cache는 요청 수에 비례하여 읽기량이 증가한다.

따라서 Attention의 메모리 접근 비용까지 고려하면
선형 계층만을 대상으로 한 AI ≈ Batch 근사는
전체 모델의 성능을 정확하게 설명하지 못할 수 있다.

### GPU 실험 전 예측

- Batch가 증가하면 Weight 재사용으로 처리량이 증가할 것으로 예상한다.
- 높은 Batch에서는 SGLang의 실행 최적화가 유리할 것으로 예상한다.
- 입력 길이가 증가하면 Prefill 연산량과 TTFT가 증가할 것으로 예상한다.
- 실제 Decode 성능은 이론적 한계보다 낮을 것으로 예상한다.

## 3. 실험 설계 — Part C

### C1. HF generate()와 SGLang 비교

- Model: Qwen3-1.7B
- Batch: 1, 8, 32
- Input Length: 512
- Output Length: 64
- Repeat: 3
- Warm-up: 실제 스크립트 설정 확인 후 기록

실험 명령 및 실제 실행 결과는 GPU 실험 후 추가한다.

### C2. 입력 길이별 TTFT 측정

- Input Length: 128, 512, 2048
- Output Length: 8
- 요청 수: 3
- Concurrency: 1

### C3. CSV 병합 및 그래프 생성

- Batch별 처리량 및 Batch Makespan
- 입력 길이별 HF Prefill 및 SGLang Client TTFT

## 4. 실험 결과

GPU 실험 후 실제 측정값 및 그래프를 추가한다.

## 5. Part D. 결과 해석

- I expected: 실험 전 예측 기록
- I changed: 변경한 실험 조건 기록
- I measured: 실제 측정 후 기록
- I found: 실제 결과 분석 후 기록

성능 차이 원인 가설 3개 및 근거는 측정 후 작성한다.

## 6. 한계

- KV Pool 계산은 이론적 상한이다.
- Roofline은 이상적인 연산 성능과 대역폭을 가정한다.
- HF generate()와 SGLang의 측정 범위는 다르다.
- HF Prefill forward와 Client TTFT는 동일한 지표가 아니다.
- 실제 GPU 측정 전에는 엔진의 성능 우위를 확정할 수 없다.

## 7. GPU 사용 기록

실험 후 실제 시작 시각, 종료 시각, 단가 및 비용을 기록한다.

- 목표 예산: $0.90
- 실제 사용 시간: 미측정
- 실제 사용 비용: 미측정

## 참고 자료

- https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/config.json
- https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json
- https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/config.json
