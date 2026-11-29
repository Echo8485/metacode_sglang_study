# Session 6 과제 = 최종 프로젝트

최종 프로젝트는 8주 과정의 별도 활동입니다. 4주차에 seed를 공지한 무작위 균등 배정으로 workload를 정하고 5–8주차에 POC를 진행합니다. 이번 수업의 반복·trace·비용 실습을 각자의 프로젝트에 적용합니다. [일정과 제출 기준](final_project.md) · [실행 코드와 예시](../final_projects/README.md)

## 최종 프로젝트 6주차 milestone (필수)

- `milestones.md`에 workload 분석, 실패를 포함한 탐색 표, 본 실험 seed와 사전 한도를 기록합니다.
- 제공 config는 강사 시작 예시입니다. 복사한 custom JSON에 **자기 후보를 최소 하나 추가하고 baseline과 직접 비교**해야 하며 제공 후보 중 winner만 고르는 것으로 끝낼 수 없습니다.
- 허용 scheduling/KV/CUDA-graph flag만 사용하고, raw `text`·`output_sha256`의 무결성과 run·summary의 divergence 수치(`output_mismatch_count`, `output_comparisons`, `output_match_percent`)를 먼저 확인합니다. text mismatch는 numerical-divergence 증거로 보고하며 exact equality나 품질 동등성을 주장하지 않습니다.
- 7주차에는 최종 run·분석·보고서·figures·clean reproduction을 동결하고, **최종 PR은 Session 8 발표 시작 24시간 전**입니다.

## 수업 실습 결과 제출 (간단히)

`submissions/session06/<github-id>/README.md`에 아래 세 가지만 붙여 주세요 (발표 없음).

- `repeat_stats.py` 출력 + "내 이전 과제의 주장 중 이 노이즈 수준에서 다시 봐야 할 것" 1개
- `trace_summary.py` 출력 3개(c1, c32, c1_nograph)와 Perfetto 스크린샷 1장, 관찰 3줄. **비교하는 세 trace는 모두 제공 H100 set이거나 모두 학생의 같은 4090 Pod set이어야 합니다.** 둘을 섞지 말고, 자신의 set은 별도 replication 표로 적습니다. 각 set의 GPU·SGLang 버전을 적어 주세요.
- 내 결과 중 SLO를 지키는 가장 싼 $/1M tokens와 그 설정. 모두 실패했다면 어떤 지표가 기준을 넘었는지 적습니다.
