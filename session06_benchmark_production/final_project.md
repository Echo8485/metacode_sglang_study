# 최종 프로젝트 — SGLang 최적화 POC

8주 과정의 마지막 발표입니다. 1주차에 프로젝트를 소개하고, 4주차에 workload를 무작위 배정합니다. **5–8주차에 프로젝트를 진행**합니다. 실습·과제와 별도로 주당 3–4시간을 잡으세요. 학생 기준 장비는 **RTX 4090**이며 개인 RunPod **총 $20 예산 중 프로젝트 $4**를 배정합니다. H100 자료는 장비를 표시한 강사 참고값일 뿐 학생 목표 수치가 아닙니다.

작동하는 기준 서버와 재현 가능한 부하를 받은 뒤, **자기 workload를 독립적으로 분석하고 어떤 설정을 실제로 채택할지** 판단하는 프로젝트입니다. 제공 설정을 그대로 고르는 활동이 아니라, 자기 후보를 만들고 실패까지 검증하는 활동입니다.

## 배정할 workload

| 트랙 | 질문 | 사용할 도구 |
|---|---|---|
| `prefix` · 공유 프롬프트 상담 서비스 | 입력 부하를 고정한 상태에서 첫 토큰을 더 빨리 보낼 수 있나? | Session 2 지연 집계, Session 3 prefix cache와 스케줄링 |
| `mixed` · 채팅 중 긴 문서 요청 | 채팅의 출력이 오래 멈추지 않으면서 문서 요청의 첫 토큰을 빠르게 보낼 수 있나? | Session 4 간섭 실험과 타임라인 |
| `batch` · 출력 생성 배치 | 전체 배치가 마감 안에 끝나면서 초당 더 많은 토큰을 생성할 수 있나? | Session 2 continuous batching, Session 5 decode graph, Session 6 반복 측정 |

선호 순위는 받지 않습니다. 강사는 4주차에 [배정 도구](../final_projects/allocate.py)의 seed를 공지하고, 학생 ID를 무작위로 섞어 세 트랙에 순환 배정합니다. 트랙별 인원 차이는 최대 1명입니다. seed와 배정 결과를 보관하며 개인 선호나 예상 난이도로 바꾸지 않습니다. 한 트랙에 여러 명이 배정돼도 **가설, 자기 후보, 실행과 해석은 각자 독립적으로** 수행합니다.

## 독립 후보와 공통 hard gate

[configs.json](../final_projects/configs.json)의 `lpm`, `lfu`, `mixed_chunk`, `decode_interval`, `cap16`, `cap32`는 **강사가 제공하는 시작 예시**입니다. 이 중 하나를 그대로 최종 답으로 고르면 안 됩니다. JSON을 복사해 baseline을 유지하면서 **자기 후보를 최소 하나 추가하고 직접 실행·평가**하세요. 제공 예시도 탐색 대조군으로 실행할 수 있지만 자기 후보를 대신하지 않습니다.

- **동일 입력:** 같은 profile·seed에서 workload 해시와 요청 ID가 같고 모든 요청이 완료되어야 합니다.
- **Lossless correctness:** server launch 전에 검토된 scheduling/KV/CUDA-graph flag만 허용하고 quantization·dtype·model/host/port 변경은 거부합니다. raw JSON의 요청별 exact `text`와 `output_sha256`을 보존하고 hash 무결성을 검증합니다. scheduling/batch 구성에 따른 numerical divergence는 숨기지 않고 run·summary의 `output_mismatch_count`, `output_comparisons`, `output_match_percent`로 보고합니다. text가 다르더라도 이 프로젝트의 성능 분석은 계속하지만, exact equality나 품질 동등성을 뜻하지는 않습니다.
- **사전 등록:** 목표 지표, mixed의 ITL/gap 한도, batch deadline, seed와 후보를 본 결과 전에 고정합니다. 실패한 시도와 한도를 넘은 run도 삭제하지 않습니다.

## 일정과 milestone

| 주차 | 필수 활동 | `submissions/final/<github-id>/`에 남길 것 |
|---|---|---|
| 1 | 프로젝트·예산·세 workload 소개 | `milestones.md` 생성, 일정과 $4 프로젝트 예산 확인 |
| 4 | 무작위 균등 배정, workload 분석, 독립 가설과 자기 후보 설계 | 배정 seed·트랙, 입력/동시성/병목 가설, 목표와 한도, 자기 후보가 바꿀 값, 예상 수치 |
| 5 | **필수 pilot:** 로컬 mock과 RTX 4090 baseline을 각각 짧게 실행 | mock/GPU 결과 경로, manifest·raw·CSV, 요청 수와 text/hash 보존 확인, 설치·실행 실패 기록 |
| 6 | baseline, 필요한 제공 대조군, **자기 후보**를 짧게 비교 | 비교표, custom config diff, 성공·실패 시도, 본 실험 후보와 이유, 갱신하지 않은 사전 한도 |
| 7 | 최종 paired 3회·stress·분석·보고서·그림·clean reproduction을 끝내고 **동결** | 최종 candidate, `run.sh`, 원시 결과, summary CSV·plot, README·figures, 깨끗한 clone의 새 결과 경로에서 재현한 기록 |
| 8 | 발표 리허설, 최종 PR, 7분 발표와 3분 Q&A | 리허설에서 찾은 표현 수정만 반영한 제출본, 발표 자료와 예상 질문 답변 |

**7주차 동결 규칙:** 7주차가 끝나면 candidate, 최종 run, 분석, 보고서 수치, figures를 바꾸는 재실험을 하지 않습니다. 제출 직전 깨끗한 clone에서 `run.sh`를 새 출력 경로로 실행해 누락 파일과 명령을 확인하는 것까지 7주차에 포함합니다. 8주차에는 오탈자와 발표 설명만 다듬습니다. 동결 후 숫자를 바꿔야 할 결함이 있으면 기존 결과를 덮어쓰지 말고 강사와 상의합니다.

**최종 PR 마감은 Session 8 발표 시작 24시간 전입니다.** 8주차에는 제출본으로 최소 한 번 7분+3분 리허설을 합니다. 일반 과제의 "다음 회차" 규칙과 혼동하지 마세요.

수업에서 쓰던 도구를 그대로 사용합니다. 반복해도 차이가 분명하지 않거나 후보가 목표를 어기면, 기준선을 유지한다는 판단도 좋은 결론입니다. 제공 설정이나 다른 학생의 결과를 자기 독립 후보로 제출하는 것은 허용되지 않습니다.

## 제출과 발표

[보고서 템플릿](../final_projects/submission_template.md)을 복사하고 아래를 포함하세요.

- `README.md` · workload 분석, 독립 가설, 조건, 자기 후보, **실패한 시도**, correctness, 결과, 기술 근거, 한계, GPU 비용.
- `milestones.md` · 1·4·5·6·7주차 기록과 배정 seed.
- `run.sh` · 기준선과 최종 자기 후보를 실행하고 사전 등록한 한도로 분석까지 수행하는 명령. [시작 스크립트](../final_projects/submission_run.sh)를 수정하며, custom config JSON도 함께 제출합니다.
- `results/` · `manifest.json`, `runs.csv`, 요청별 `text`/`output_sha256`이 있는 raw JSON, `summary.csv`, 근거 로그 발췌와 clean reproduction 결과.
- `figures/` · `summary.png`를 포함한 핵심 그래프와 stress 비교 자료. 큰 trace는 수업에서 정한 별도 저장 위치에 올립니다.

발표 7분에는 workload가 어려운 이유, 자기 가설, 실패한 시도를 포함한 시도표, correctness, 결과와 근거, 한계를 넣습니다. **무슨 설정을 실제로 배포할지**, 그래프의 어느 점을 보고 결정했는지, 로그나 trace의 어느 줄이 설명을 뒷받침하는지를 말하세요. Q&A 3분에서는 한도나 workload 조건 하나가 바뀔 때 기존 데이터로 어디까지 답할 수 있는지와 왜 실패한 후보를 채택하지 않았는지를 설명합니다.

## 채점 (20점)

| 항목 | 점수 | 확인할 것 |
|---|---:|---|
| Workload 분석과 독립 가설 | 3 | 병목 가설, 방향·수치 예측, 자기 후보와 사전 기준이 분명함 |
| 실험 설계와 correctness | 4 | 조건 통제, 허용 flag, raw text/hash 무결성, divergence 보고, 반복, 고정한 성공 기준 |
| 재현성 | 3 | `run.sh`, custom config, manifest, 원시 자료, 실패 실행 구분, clean reproduction |
| 결과와 근거 | 6 | 실패 시도를 포함해 목표를 적용하고 CSV·로그·trace로 설명 |
| 한계와 stress 분석 | 2 | 조건 하나를 바꿨을 때 판단과 근거가 어떻게 달라졌는지 설명 |
| GPU 사용 기록 | 2 | 파일 보관, 사용 시간·실제 비용, RTX 4090 예산 안 실행 |

비허용 flag나 divergence 수치 누락·축소를 숨기고 성능을 주장하면 해당 candidate의 결과와 근거를 인정하지 않습니다. AI로 코드나 그래프를 만들고 문장을 다듬어도 되지만, 제출 설정과 수치는 직접 실행해 확인하고 발표에서 본인 결과 한 점과 관련 근거를 설명해야 합니다.

[실행 가이드와 소스](../final_projects/README.md) · [실제 실패를 포함한 작성 예시](../docs/worked-results/project/capstone_example.md) · [강사 운영과 리허설](../final_projects/instructor.md)
