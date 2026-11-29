# 3. Radix tree와 공유 prefix

## 측정 범위와 재현 명령

이 답안의 숫자는 **2026-11-29, H100 80GB 1장, Qwen3-1.7B, SGLang 0.5.23**에서 얻은 참고 실행입니다. 학생 RTX 4090의 지연·처리량·자동 KV pool 크기·실습 시간이나 $20 예산을 이 값으로 추정하지 않습니다. `--max-total-tokens 24000`도 학생 GPU의 자동 설정이 아니라 정책 차이를 강제로 드러낸 조건입니다.

```bash
# KV pool, cached token, cold/warm
bash common/launch.sh baseline
grep -E "Load weight end|KV Cache is allocated|max_total_num_tokens=" logs/server_baseline.log
python3 session03_kvcache_radix/code/prefix_basics.py
python3 session03_kvcache_radix/code/prefix_sweep.py --out results/s03_prefix_sweep.csv
bash common/stop.sh

# 공유 비율: 입력 총 2048, 출력 128, 요청 64, 동시성 16으로 고정
bash common/launch.sh baseline
for SHARE in 0 1024 1536; do
  SUFFIX=$((2048 - SHARE))
  python3 common/loadgen.py --num 64 --concurrency 16 --shared-prefix-len "$SHARE" \
    --input-len "$SUFFIX" --output-len 128 --flush --tag "share$SHARE" \
    --out results/s03_share.csv
done
bash common/stop.sh
python3 common/plot.py results/s03_share.csv --x sharing_ratio \
  --y output_tok_per_s,ttft_ms_p50 --out figures/s03_share.png

# 선택: 같은 75% prefix에서 cache만 끄기
bash common/launch.sh noradix --disable-radix-cache
python3 common/loadgen.py --num 64 --concurrency 16 --shared-prefix-len 1536 \
  --input-len 512 --output-len 128 --flush --tag noradix1536 --out results/s03_noradix.csv
bash common/stop.sh

# 선택: 인위적으로 좁힌 pool에서 정책 비교
bash session03_kvcache_radix/code/policy_compare.sh 24000
python3 session02_architecture_batching/code/bench_to_csv.py results/s03_policy.jsonl
```

`prefix_basics.py`와 `prefix_sweep.py`는 flush가 실패하면 중단합니다. 이전 실행의 warm 데이터를 cold 결과로 쓰지 않는 것이 측정의 출발점입니다.

## 1. KV pool 손계산과 실측

[로그 발췌](data/s03_kv_pool.log)에서 기본 서버는 `#tokens=579196`, K 30.93 GB + V 30.93 GB였습니다. Qwen3-1.7B의 112 KiB/token을 적용하면

```text
579196 × 112 KiB ÷ (1024 × 1024) = 61.8648 GiB
30.93 + 30.93                  = 61.86 (로그 표기 합)
```

으로 맞습니다. `--mem-fraction-static 0.5`는 336,445 token이었습니다. 0.5가 weight·activation·graph·여유분까지 포함한 비율이므로 token 수가 정확히 절반이 되지 않는 것이 오히려 정상입니다. 24 GiB 학생 카드의 pool은 해당 카드 로그에서 다시 계산해야 합니다.

## 2. `cached_tokens`와 cold/warm sweep

`prefix_basics.py`에서 처음 요청은 cached 0, 1,000-token 공통 prefix 뒤 suffix를 바꾼 요청은 1,000, 같은 1,050-token 요청은 1,049였습니다. 마지막 위치의 logits가 필요하므로 마지막 token은 다시 forward합니다.

[원본 sweep CSV](data/s03_prefix_sweep.csv)의 각 행은 다섯 반복의 중앙값입니다.

| prefix | cold p50 TTFT (ms) | warm p50 TTFT (ms) | warm cached |
|---:|---:|---:|---:|
| 0 | 7.41 | 7.45 | 0 |
| 1024 | 10.80 | 8.07 | 1024 |
| 4096 | 29.42 | 8.60 | 4096 |
| 8192 | 60.80 | 9.35 | 8192 |

8K에서는 cold 대비 warm이 `60.80 / 9.35 = 6.50배` 빨랐고 TTFT는 84.62% 줄었습니다. warm cached는 입력 8,256의 99.22%였지만 TTFT가 0이 되지는 않았습니다. 고유 suffix 64 token의 forward, 앞 KV를 읽는 attention, HTTP·스케줄링 비용이 남기 때문입니다. 0-prefix의 cold 7.41과 warm 7.45처럼 이득이 없는 조건에서는 반복 변동이 그대로 보입니다. 이 다섯 번의 H100 실행을 다른 GPU의 고정 계수로 쓰지 않습니다.

멀티턴의 6번째 요청은 token ID를 이어 붙였을 때 `472/491`, 텍스트를 다시 토크나이즈했을 때 `475/495`가 hit여서 둘 다 약 96%였습니다. 분모가 달라 cached 숫자만으로 어느 표현이 낫다고 고를 수 없습니다. 처음 달라지는 token ID 위치를 기록해야 template이나 경계 효과를 구분할 수 있습니다. [6개 턴 출력](data/s03_multiturn.txt)

## 3. 과제 A 손 추적

아래는 [시뮬레이터 명령](../../session03_kvcache_radix/assignment.md)을 용량 16으로 실행한 결과와 같습니다.

| 요청 | cached | 새 할당 | split | eviction |
|---|---:|---:|---|---|
| SYSTEMHELLO | 0 | 11 | | |
| SYSTEMBYE | 6 | 3 | SYSTEM / HELLO | |
| SYSTEMHELP | 9 | 1 | HEL / LO | |
| CHAT | 0 | 4 | | BYE |
| SYSTEMBYEBYE | 6 | 6 | | LO, P, HEL |

다섯 번째 요청은 SYSTEM을 재사용하며 그 경로를 보호합니다. 오래된 lock-0 leaf를 반납한 뒤 BYEBYE를 답니다. 이 시뮬레이터는 요청을 하나씩 끝내므로 실제 서버의 동시 실행과 경로별 lock 수를 그대로 재현하지 않습니다.

## 4. 과제 B workload와 계산

`sharing_ratio = shared_prefix_len / (shared_prefix_len + input_len)`입니다. [필수 부하 CSV](data/s03_share.csv)는 새 열을 그대로 보여 주며, 손으로 만든 보조 스키마가 필요 없습니다.

| sharing_ratio | cache_hit_rate | output tok/s | p50 TTFT (ms) |
|---:|---:|---:|---:|
| 0.00 | 0.0000 | 3089.0317 | 106.6191 |
| 0.50 | 0.4609 | 3807.1107 | 77.0540 |
| 0.75 | 0.6914 | 4352.6369 | 47.1163 |

75%에서 0% 대비 처리량은 `4352.6369 / 3089.0317 = 1.409배`, p50 TTFT는 `106.6191 / 47.1163 = 2.263배` 개선(55.81% 감소)했습니다. 입력 prefill을 아껴 TTFT가 크게 줄지만 출력 128 token의 decode와 KV 읽기는 남으므로 전체 wall 시간의 처리량 개선은 더 작았습니다.

첫 batch를 무시한 단순 상한과 실제 hit는 다음과 같습니다.

```text
50% 상한 = 0.50 × 63/64 = 0.4921875, 실제 0.4609
75% 상한 = 0.75 × 63/64 = 0.73828125, 실제 0.6914
```

동시에 들어온 첫 요청들은 서로의 prefix가 tree에 들어가기 전에 계산할 수 있으므로 상한보다 낮습니다.

[no-radix 대조군](data/s03_noradix.csv)은 같은 75%에서 3106.941 output tok/s, cached 0이었습니다. cache ON 75%는 이 대조군보다 1.401배였습니다. 반대로 no-radix 75%와 radix ON 0%를 비교하면 prefix 구성까지 함께 바뀌므로 cache 효과만의 대조가 아닙니다. 한 번 실행의 작은 차이를 재현 가능한 우열로 확대하지 않습니다.

## 5. 선택 실습 LPM/FCFS: 이득과 실패한 예측

24,000-token pool에서 두 정책 모두 256개 요청을 완료했습니다. [정책 CSV](data/s03_policy.csv)와 [서버 로그 집계](data/s03_policy_log_summary.txt)를 함께 읽습니다.

| 정책 | cache hit | sum_new_token | output tok/s | p99 TTFT (ms) |
|---|---:|---:|---:|---:|
| LPM | 0.815 | 109395 | 4771.8007 | 2194.5583 |
| FCFS | 0.455 | 321682 | 2502.7670 | 2482.3655 |

LPM 처리량은 1.907배였고 재계산한 입력도 적었습니다. 그런데 **LPM이 tail을 악화시킨다는 예측은 이 실행에서 재현되지 않았습니다.** p99 TTFT가 오히려 11.59% 낮았습니다. cache 재사용 이득이 이 workload에서는 starvation 비용보다 컸다고 해석할 수 있지만, 한 실행으로 모든 부하의 공정성을 판단할 수는 없습니다. miss인 prefix가 계속 도착하는 workload와 반복 측정으로 실패 조건을 따로 찾아야 합니다.

## 6. 과제 D 코드 리딩

1. `default_radix_cache_factory`의 마지막 분기에서 `create_unified_radix_cache`를 따라갑니다. 기본 Qwen3 dense 모델은 `FULL` component의 `UnifiedRadixCache`를 만듭니다. [캐시 팩토리](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/mem_cache/registry.py#L134-L174)
2. `--disable-radix-cache`를 주어도 이 모델에서는 `UnifiedRadixCache`를 만듭니다. disable 모드의 `_match_tree`가 `empty_match_result`를 반환하므로 기존 prefix KV를 가져오지 않습니다. [비활성화 분기](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/mem_cache/registry.py#L76-L90) · [prefix 조회](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/mem_cache/unified_radix_cache.py#L580-L588)
3. split된 새 부모도 기존 child를 쓰던 요청들의 경로에 들어갑니다. child의 `lock_ref`를 넘겨야 요청이 끝날 때까지 두 조각을 모두 보호할 수 있습니다. [split 코드](https://github.com/sgl-project/sglang/blob/v0.5.23/python/sglang/srt/mem_cache/radix_cache.py#L620-L633)

## 7. 과제 C를 고른 경우

| 비교 | 확인할 근거 |
|---|---|
| 기본 page vs page 16 | 같은 요청의 `cached_tokens`와 `#new-token`. 1,000-token 공통 prefix가 16의 배수 어디까지 맞는지 계산 |
| Chat template thinking ON/OFF | 턴 별 `usage.prompt_tokens_details.cached_tokens`, token ID가 처음 달라지는 위치, 바뀐 이전 assistant 턴 |
| LRU vs LFU | pool과 스케줄링 정책을 고정하고 cache hit, 재계산 입력 token, p95 TTFT를 비교 |

이 네 변형에는 이번 main H100 실측 예시가 없습니다. 위 H100 표를 학생 RTX 4090 결과로 옮기지 말고 각자 원본 CSV·로그·GPU 기록으로 답해야 합니다.
