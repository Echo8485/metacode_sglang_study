# Session 1 과제 — “숫자로 말하는 추론의 기초”

> 마감: Session 2 시작 24시간 전 PR · GPU 예산 **$0.9 목표** (RTX 4090 실행 시간·예산은 아직 검증되지 않았으므로 실제 사용량을 기록)
>
> 제출: `submissions/session01/<github-id>/README.md` ([templates/report_template.md](../templates/report_template.md) 기반)와 아래 원시 산출물

## Part A. KV cache 손계산 (GPU 불필요, 30분)

아래 모델의 공개 `config.json`을 열어 표를 채우세요. `head_dim`이 없으면 `hidden_size / num_attention_heads`로 구합니다. weight 계산에는 전체 파라미터 수(Qwen3-1.7B는 이 수업에서 1.72B, 나머지는 모델 카드의 전체 수)를 사용합니다. `common/kvcalc.py`로 검산해도 좋지만 **공식에 대입한 식을 README에 남기세요.**

| 모델 | layers | q heads | kv heads | head_dim | KV / token (BF16) | weights (BF16) |
|---|---:|---:|---:|---:|---:|---:|
| [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/config.json) | | | | | | |
| [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json) | | | | | | |
| [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/config.json) | | | | | | |

질문 (각 2–3문장):

1. RTX 4090(24 GiB)에서 `mem_fraction_static = 0.7`이라고 할 때, 각 모델의 KV pool 용량을 추정하세요. 그 pool로 **입력과 출력을 합쳐 4,096 token인 요청**을 몇 개 담을 수 있나요? weight 크기도 GiB로 바꿔 계산합니다.
2. 8B 모델을 BF16으로 4090에 올리면 무슨 일이 생기는가? 이 문제를 풀 수 있는 방법 두 가지를 추측해 보세요.
3. Qwen3-8B가 MHA(= kv heads = q heads)였다면 1번 답은 어떻게 바뀌는가?

## Part B. Roofline 손계산 (GPU 불필요, 20분)

RTX 4090 기준 가정: BF16 ≈ 165 TFLOPS, 메모리 대역폭 ≈ 1.0 TB/s.

1. Qwen3-1.7B의 batch=1 decode step 이론 하한(ms)과 그때의 최대 token/s를 계산하세요.
2. linear layer만 생각할 때 batch가 몇부터 decode가 compute-bound가 되는가? (AI ≈ B를 ridge와 비교)
3. context가 2K인 요청 B개를 decode하면 KV 읽기 bytes는 얼마인가? **B = 8, 32, 128** 각각에 대해 weight bytes와 KV bytes를 나란히 적고, 2번 근사가 현실에서 왜 잘 안 맞는지 설명하세요.

## Part C. 측정 (GPU 필요)

### C1. 공정한 HF `generate()` ↔ SGLang 비교 — 필수

**엔진 속도 주장에 HF 수동 decode만 쓰지 않습니다.** HF `generate()`와 SGLang을 둘 다 실행해 batch, 입력 512, 출력 64, 반복 3회를 맞춥니다. 먼저 서버를 꺼 HF가 GPU를 혼자 쓰게 합니다.

```bash
bash common/stop.sh
python3 session01_fundamentals/code/hf_generate_baseline.py \
  --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
  --out results/s01_hf.csv

bash common/launch.sh s01_compare
python3 session01_fundamentals/code/sglang_same_workload.py \
  --batches 1,8,32 --in-len 512 --out-len 64 --repeat 3 \
  --out results/s01_sglang.csv
```

SGLang 스크립트는 요청 수와 `completion_tokens=64`를 검사합니다. 실패한 행은 처리량 비교에 쓰지 않고 서버 로그와 함께 보고합니다.

### C2. 입력 길이 → TTFT — 필수

같은 서버에서 이어서 실행합니다.

```bash
for n in 128 512 2048; do
  python3 common/loadgen.py --num 3 --concurrency 1 --flush \
    --input-len "$n" --output-len 8 \
    --tag "s01_${n}" --out results/s01_ttft_vs_inlen.csv
done
python3 common/logparse.py logs/server_s01_compare.log \
  > results/s01_compare_log_summary.txt
bash common/stop.sh
```

세 점의 작은 차이를 해석하기 어려우면 같은 길이를 반복해 중앙값을 확인합니다. 4K·8K는 선택이며 필수 두 엔진 비교를 대신하지 않습니다.

### C3. 그래프 입력 만들기 — 스키마 병합 도구

수동 CSV와 서버 CSV의 열 이름이 달라도 손으로 다시 입력하지 않습니다. 다음 도구가 **공정한 엔진 비교용 batch 표**와 **측정 범위를 표시한 input 표**를 만듭니다. 두 엔진의 `batch/in_len/out_len` 조합이 다르면 오류로 멈춥니다.

```bash
python3 session01_fundamentals/code/prepare_plots.py \
  --manual results/s01_manual.csv \
  --hf-generate results/s01_hf.csv \
  --sglang results/s01_sglang.csv \
  --ttft results/s01_ttft_vs_inlen.csv \
  --out-dir results/s01_plots

python3 common/plot.py results/s01_plots/s01_plot_batch.csv \
  --x batch --y tokens_per_s,batch_makespan_s --group scope --logx \
  --out figures/s01_engines.png
python3 common/plot.py results/s01_plots/s01_plot_input.csv \
  --x input_len --y ms --group scope --logx \
  --out figures/s01_input_ttft.png
```

제출 그래프와 해석:

1. **batch → 처리량과 batch makespan** · HF `generate()`와 SGLang을 비교합니다. `tokens_per_s = batch × out_len / batch_makespan_s`입니다. HF는 모델 로딩·입력 ID 생성을 제외한 `generate()` 구간, SGLang은 클라이언트 제출부터 마지막 HTTP 응답까지입니다. `batch_makespan_s`를 개별 요청 E2E라고 부르지 않습니다.
2. **입력 길이 → 응답 시작 시간** · HF manual의 prefill forward와 SGLang 클라이언트 TTFT를 두 선으로 그립니다. 후자에는 요청 준비·대기·HTTP·detokenize가 포함되므로 순수 GPU prefill 비교가 아님을 캡션에 적습니다.

제출 파일: `env.txt`, 위 명령, `s01_manual.csv`, `s01_hf.csv`, `s01_sglang.csv`, `s01_ttft_vs_inlen.csv`, `server_s01_compare.log`, 두 원본 그래프 입력 CSV와 PNG. derived CSV만 두고 원본 CSV를 빼지 않습니다.

## Part D. 해석 (README 본문)

1. 4문장 (I expected / I changed / I measured / I found) — C3 그래프 1번에 대해 씁니다. 실제 측정에서 어느 엔진이 빨랐는지 먼저 적고, 배율에는 batch와 측정 범위를 붙입니다.
2. 공정하게 맞춘 측정에서 빨랐던 엔진의 원인 가설 **3개**를 적고, 오늘 데이터로 가장 그럴듯한 하나를 고른 근거를 쓰세요. SGLang이 빠르지 않았다면 그 사실을 그대로 보고합니다. HTTP 포함 여부 같은 남은 교란도 한 가지 적습니다.
3. 그래프 2번에서 입력이 길어지면 무엇이 보이나요? 세 점뿐인 데이터로 미세한 순서를 일반화하지 말고, 다음에 반복할 조건을 적습니다.

## 채점 기준 (10점)

| 항목 | 점수 | 기준 |
|---|---:|---|
| Part A 정확성 | 2 | 공식 대입 과정과 숫자가 맞음 |
| Part B 추론 | 2 | KV 읽기가 batch 효과를 상쇄한다는 점을 숫자로 보임 |
| Part C 재현성 | 2 | **HF generate·SGLang 둘 다**, 동일 workload, 명령·환경·원시 CSV·서버 로그 포함 |
| Part D 해석 | 3 | 측정 범위를 구분하고 예측과 결과의 차이를 개념으로 설명 |
| GPU 사용 기록 | 1 | 실제 시간·비용 기록 |

## 다음 회차 발표 (2–3명 × 5분)

[templates/presentation_template.md](../templates/presentation_template.md) 형식. 특히 **Part D-2의 가설과 아직 제거하지 못한 교란**을 발표해 주세요.
