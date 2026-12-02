# Session NN 과제 — <이름 / GitHub ID>

## 0. 한 줄 요약
> 예: Qwen3-1.7B / RTX 4090에서 동시성을 1→64로 올리면 output throughput은 11배, p95 TTFT는 6배 증가했다. SLO(p95 TTFT < 300 ms) 기준 sweet spot은 동시성 16.

## 1. 실험 환경
`logs/env.txt` 내용을 그대로 붙이세요.

```text
date:
GPU / driver:
sglang / torch / cuda:
model:
```

서버 실행 명령 (로그 첫 줄 `# CMD:` 복사):

```bash
python3 -m sglang.launch_server --model-path ... 
```

## 2. 질문과 예측 (실행 전에 작성!)

| 질문 | 예측 (숫자로) | 근거 |
|---|---|---|
| | | |

## 3. 실험 설계

- 고정한 것: GPU, 모델, 입력 길이, 출력 길이, 요청 수, sampling (temperature=0, ignore_eos)
- 바꾼 것 (하나만):
- 반복 횟수 / warm-up:
- 실행한 명령:

```bash
```

## 4. 결과

| 조건 | metric 1 | metric 2 | ... |
|---|---:|---:|---|
| | | | |

![graph](figures/xxx.png)

## 5. 해석 — I expected / I changed / I measured / I found

- **I expected**:
- **I changed**:
- **I measured**:
- **I found**:

왜 그런 결과가 나왔는가? (이번 회차 이론 + 코드 위치)

## 6. 한계
- 이 실험으로 말할 수 없는 것:

## 7. GPU 사용 기록

| 날짜 | GPU | 시작 | 종료 | 단가 ($/h) | 비용 | 한 일 |
|---|---|---|---|---:|---:|---|
| | | | | | | |
### Part A. KV Cache 손계산

#### A-1. 모델별 설정 및 메모리 계산

| 모델 | Layers | Q Heads | KV Heads | Head Dim | KV/token (BF16) | Weight (BF16) |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-1.7B | 28 | 16 | 8 | 128 | 112 KiB | 3.204 GiB |
| Qwen3-8B | 36 | 32 | 8 | 128 | 144 KiB | 15.274 GiB |
| Qwen2.5-7B-Instruct | 28 | 28 | 4 | 128 | 56 KiB | 14.175 GiB |

#### 계산 공식

KV Cache/token = 2 × Layers × KV Heads × Head Dim × 2 Bytes

Weight = 전체 파라미터 수 × 2 Bytes

1. Qwen3-1.7B

   - KV Cache = 2 × 28 × 8 × 128 × 2
   - 결과: 114,688 Bytes = 112 KiB
   - Weight = 1.72 × 10⁹ × 2 / 1024³ = 약 3.204 GiB

2. Qwen3-8B

   - KV Cache = 2 × 36 × 8 × 128 × 2
   - 결과: 147,456 Bytes = 144 KiB
   - Weight = 8.2 × 10⁹ × 2 / 1024³ = 약 15.274 GiB

3. Qwen2.5-7B-Instruct

   - Head Dim = 3584 / 28 = 128
   - KV Cache = 2 × 28 × 4 × 128 × 2
   - 결과: 57,344 Bytes = 56 KiB
   - Weight = 7.61 × 10⁹ × 2 / 1024³ = 약 14.175 GiB

#### A-2. KV Pool 및 최대 요청 수

RTX 4090의 VRAM을 24 GiB, mem_fraction_static을 0.7로 설정한다.

Static Memory = 24 × 0.7 = 16.8 GiB

KV Pool = Static Memory - Weight

최대 요청 수 = floor(KV Pool Bytes / (4096 × KV Bytes/token))

| 모델 | KV Pool | 요청당 KV Cache | 최대 요청 수 |
|---|---:|---:|---:|
| Qwen3-1.7B | 13.596 GiB | 448 MiB | 31 |
| Qwen3-8B | 1.526 GiB | 576 MiB | 2 |
| Qwen2.5-7B-Instruct | 2.625 GiB | 224 MiB | 12 |

계산 결과는 Weight와 KV Cache를 중심으로 계산한 이론적 상한이다. 실제 환경에서는 CUDA Graph, Activation, 메모리 관리 및 스케줄러 설정 등의 영향을 받을 수 있다.

#### A-3. 8B 모델을 RTX 4090에 올렸을 때의 문제점

Qwen3-8B는 BF16에서 약 15.274 GiB의 Weight 메모리를 사용한다. 따라서 주어진 static memory 조건에서 KV Pool은 약 1.526 GiB만 남으며 높은 동시성이나 긴 Context 처리에 제약이 발생한다.

해결 방법은 다음 두 가지를 고려할 수 있다.

- INT8 또는 INT4 양자화를 적용하여 Weight 메모리를 감소시킨다.
- 실행 안정성을 확인하면서 mem_fraction_static을 조정하여 KV Pool 공간을 확보한다.

#### A-4. Qwen3-8B가 MHA 구조인 경우

KV Heads가 8개에서 32개로 증가한다고 가정한다.

KV Cache/token = 2 × 36 × 32 × 128 × 2

= 589,824 Bytes = 576 KiB

기존 GQA보다 토큰당 KV Cache 사용량이 4배 증가한다.

4,096토큰 요청 하나에 필요한 KV Cache는 2.25 GiB이다. 기존 Weight 크기를 고정하더라도 KV Pool은 약 1.526 GiB이므로 완전한 4,096토큰 요청을 하나도 수용할 수 없다.

#### A-5. 검산

제공된 common/kvcalc.py를 사용하여 손계산 결과를 검산한다.

Qwen2.5-7B-Instruct의 실행 결과는 다음과 같다.

- KV per token: 57,344 Bytes
- Weight: 14.2 GiB
- KV Pool: 약 2.6 GiB
- 최대 저장 토큰: 49,157개

이 결과는 GPU 실측이 아닌 모델 설정 기반의 이론 계산 결과이다.

### Part B. Roofline 손계산

#### B-1. Batch=1 Decode 이론 하한

실험 가정:

- GPU: RTX 4090
- BF16 연산 성능: 165 TFLOPS
- 메모리 대역폭: 1.0 TB/s
- 모델: Qwen3-1.7B
- Weight: 1.72 × 10⁹ × 2 = 3.44 GB

Decode 이론 하한:

T = Weight Bytes / Memory Bandwidth

= 3.44 × 10⁹ / 10¹²

= 0.00344초

= 3.44 ms

이론 최대 처리량:

1000 / 3.44 = 약 290.7 tokens/s

#### B-2. Compute-bound 전환점

Ridge Point = Peak Compute / Memory Bandwidth

= 165 × 10¹² / 10¹²

= 165 FLOPs/Byte

선형 계층에서 Arithmetic Intensity ≈ Batch라고 가정하면 Batch 165에서 Memory-bound와 Compute-bound의 경계에 도달한다.

#### B-3. Context 2K에서 Batch별 KV 읽기량

Context Length = 2048 tokens

KV Cache/token = 114,688 Bytes

KV 읽기량 = Batch × 2048 × 114,688 Bytes

| Batch | Weight Bytes | KV Cache Bytes |
|---:|---:|---:|
| 8 | 3.44 GB | 1.879 GB |
| 32 | 3.44 GB | 7.516 GB |
| 128 | 3.44 GB | 30.065 GB |

Batch가 증가하면 Weight를 여러 요청에서 재사용할 수 있지만 KV Cache 읽기량은 요청 수에 비례하여 증가한다.

따라서 Attention의 메모리 접근 비용까지 고려하면 선형 계층만을 기준으로 한 AI ≈ Batch 근사는 실제 전체 모델의 성능을 정확하게 표현하지 못할 수 있다.

#### GPU 실험 전 예측

- Batch가 증가하면 Weight 재사용으로 전체 처리량이 증가할 것으로 예상한다.
- SGLang의 실행 최적화가 높은 Batch에서 유리할 것으로 예상하지만 실제 측정으로 확인해야 한다.
- 입력 길이가 증가하면 Prefill 연산량이 증가하여 TTFT도 증가할 것으로 예상한다.
- 실제 Decode 성능은 CUDA Kernel, Attention, Sampling 등의 추가 비용으로 인해 이론적 한계보다 낮을 것으로 예상한다.