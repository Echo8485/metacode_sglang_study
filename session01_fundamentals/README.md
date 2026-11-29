# Session 1 — LLM 추론의 기초 & 첫 SGLang 서버

> **핵심 질문:** token 하나는 어떻게 만들어지고, 왜 `model.generate()`만으로는 서빙을 못 하는가?

## 학습 목표

이 회차가 끝나면 다음을 **자기 말로, 숫자를 섞어서** 설명할 수 있다.

- [ ] autoregressive loop 한 바퀴 (tokenize → forward → logits → sample → append)
- [ ] prefill과 decode가 왜 다른 종류의 일인지 (compute-bound vs memory-bound)
- [ ] KV cache가 없으면 무엇이 반복 계산되는지, `config.json`으로 KV 크기를 계산하는 법
- [ ] "batch=1 decode의 이론적 최저 시간 ≈ weight bytes / 메모리 대역폭"
- [ ] TTFT / ITL / TPOT / E2E / throughput 정의와 측정 위치
- [ ] SGLang 서버를 띄우고 native API와 OpenAI 호환 API로 요청을 보내는 법

## 타임테이블 (120분)

| 시간 | 순서 | 자료 |
|---|---|---|
| 0:00–0:15 | **오리엔테이션** (발표 대신): 스터디 목표·원칙·예산 규칙, RunPod 계정 확인 · 로컬 mock 확인 | |
| 0:15–0:55 | **이론** — 강의 노트 상단의 40분 진행안. GPU는 실습 준비에 필요한 시점에만 시작 | [lecture.md](lecture.md) |
| 0:55–1:50 | **실습** — 55분 라이브 경로 0·1·3·5. HF `generate()`와 SGLang의 공정한 비교는 과제에서 둘 다 필수 실행 | [lab.md](lab.md) |
| 1:50–2:00 | **과제 안내** | [assignment.md](assignment.md) |

## 사전 준비 (수강생, 수업 전 집에서)

- [ ] RunPod 가입, 크레딧 $20 확인
- [ ] 이 레포 fork → 로컬 clone
- [ ] 로컬에서 `python3 common/mock_server.py` + `python3 common/client.py --input-len 128` 이 동작하는지 확인
      (Python 3.10+, `pip install requests matplotlib pandas`)
- [ ] (선택) "Attention Is All You Need"의 Figure 1, 또는 Transformer decoder 구조 그림 한 번 보기

## 최종 프로젝트 소개 — 1주차 milestone

`prefix`·`mixed`·`batch` 중 **4주차에 무작위 균등 배정된 한 workload를 각자 독립적으로 최적화**합니다. 제공 config는 시작 예시일 뿐이며 자기 후보를 추가해야 합니다. 개인 RTX 4090의 총 $20 예산 중 프로젝트 $4, 7주차 결과 동결, 8주차 발표를 안내합니다.

수업 뒤 `submissions/final/<github-id>/milestones.md`를 만들고 프로젝트 일정·예산·제출 경로를 기록하는 것까지 1주차 소유 milestone입니다. 아직 선호 트랙이나 제공 후보를 정하지 않습니다. [프로젝트 전체 계약](../session06_benchmark_production/final_project.md)

## 강사 체크리스트

- [ ] 수업 전날 [lab.md](lab.md)를 직접 끝까지 리허설하고 **본인 숫자로 예시 표 채워 두기** (lecture의 "예측 질문" 정답 확인용)
- [ ] CUDA 13 필터·템플릿 방식(A/B) 확정 → 수강생 공지
- [ ] 이론 중 §5(roofline)는 화이트보드로 직접 계산하며 진행 — 이 회차의 핵심
- [ ] 실습 종료 10분 전 "결과 다운로드 → Terminate" 일괄 안내

## 이번 회차 GPU 예산 목표: $1.8 (수업 $0.9 + 과제 $0.9)

H100 리허설은 명령과 산출물만 확인했습니다. RTX 4090의 실제 소요 시간·비용·자동 메모리 설정은 아직 검증하지 않았으므로 목표를 초과하면 실제 기록과 함께 보고합니다.
