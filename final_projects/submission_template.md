# 최종 프로젝트 보고서

## 1. 배정과 workload 분석

- 무작위 배정 seed와 트랙:
- 요청 수, 입력·출력 길이, client 동시성, standard→stress 변화:
- 이 workload에서 어려운 점과 예상 병목:
- 관찰할 클라이언트 지표와 서버 로그/trace 근거:

## 2. 독립 가설과 사전 등록

결과를 보기 전에 기록한 내용을 옮깁니다.

- **자기 후보 이름과 baseline 대비 변경 값 한 가지:**
- 목표 지표, mixed ITL/gap 한도 또는 batch deadline:
- 탐색 seed와 본 실험 seed, 실행 순서:
- 수치 예측과 그 이유:
- 제공 예시와 다른 점, 다른 학생과 독립적으로 정한 부분:

## 3. 실행 조건

- GPU, SGLang 버전, 모델, 서버 인자, workload profile, 실행 순서
- 저장소 커밋과 `bash submissions/final/<github-id>/run.sh` 실행 위치
- custom config JSON과 `milestones.md` 경로
- clean reproduction에 사용한 깨끗한 clone과 새 출력 경로

## 4. 시도 기록 — 성공과 실패를 모두 적습니다

제공 예시를 실행한 대조군과 자기 후보를 구분합니다. 후보에서 제외한 이유가 "실패"라도 행을 지우지 마세요.

| 시도 | 제공 예시/자기 후보 | 가설 | 설정과 실행 경로 | 결과와 한도 위반 | 채택/제외 이유와 다음 행동 |
|---|---|---|---|---|---|
| baseline | 제공 baseline | | | | |
| 실패한 시도 1 | | | | | |
| 자기 후보 1 | | | | | |

## 5. Correctness와 numerical divergence

| profile | seed | candidate | 허용 flag만 사용 | workload hash·요청 ID 일치 | 저장 output hash 무결성 | mismatch / comparisons | match % | 조사 |
|---|---|---|---|---|---|---:|---:|---|
| | | | | | | | | |

사용한 custom config, raw JSON, `runs.csv`, `summary.csv` 경로와 분석 명령을 적습니다. 입력·요청 ID 불일치나 저장 hash 손상은 분석 중단 원인입니다. 반대로 text mismatch 자체는 성능 분석을 중단하지 않으므로 **run별 수치와 summary 합산을 빠뜨리지 말고**, mismatch 요청 ID와 raw text 조사 내용을 남깁니다. `output_match_percent=100`이어도 다른 서버·batch composition의 exact equality를 일반화하지 않습니다.

## 6. 최종 결과

`summary.csv`와 그래프 한 장으로 비교합니다. 각 profile에서 목표 통과 여부, seed별 차이, 평균 차이와 95% 구간을 적습니다. 모든 후보가 실패했다면 어떤 run과 지표가 기준을 넘었는지 남깁니다.

## 7. 왜 그렇게 나왔나

그래프의 한 지점과 **실패한 시도의 한 지점**을 각각 선택합니다. 일치하는 CSV 행과 로그나 trace를 연결하고, 어떤 다른 설명을 검증했는지 또는 아직 검증하지 못했는지 적습니다. cache hit나 throughput이 좋아져도 목표 지표가 나빠진 결과를 숨기지 마세요.

## 8. 추천과 한계

어떤 설정을 배포할지, stress에서 판단이 유지됐는지, 출력이 달라진 후보를 어떻게 처리했는지 적습니다. H100 참고값과 자기 RTX 4090 결과를 구분하고, seed·반복·실행 순서·clean reproduction의 한계와 추가로 한 번만 실험할 수 있다면 무엇을 재겠는지 씁니다.

## 9. 발표와 Q&A 준비

7분 발표에서 workload 분석, 실패한 시도, 결과·근거·한계에 배분할 시간을 적습니다. "한도를 더 엄격하게 바꾸면?", "출력이 다르면?", "stress에서 실패하면?"에 대한 3분 Q&A 답변을 준비합니다.

## 10. GPU 사용 기록

Pod 종류, Deploy 시간당 단가, 사용 시간, Billing 내역, 실패로 소비한 시간과 원인을 적습니다. 총 $20 중 프로젝트 사용액이 $4 안인지 확인합니다.
